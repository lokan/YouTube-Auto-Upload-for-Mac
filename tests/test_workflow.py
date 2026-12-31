import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock
from urllib.parse import parse_qs, urlsplit

from google.oauth2.credentials import Credentials
from httplib2 import Response

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ytau")]
import auth
import install
import messages
from messages import Problem
import queue_files as queue
import transfer


class Isolated(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.admin = self.root / "0 - ADMIN"
        self.inbox = self.root / "1 - INBOX"
        self.done = self.root / "2 - DONE"
        self.failed = self.root / "3 - FAILED"
        self.log = self.root / "4 - LOGS/uploads.log"
        for folder in (self.admin, self.inbox, self.done, self.failed):
            folder.mkdir()
        self.mock(socket.socket, "connect", side_effect=AssertionError("network disabled"))

    def mock(self, module, name, **kwargs):
        p = patch.object(module, name, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def video(self, name="Concert.MP4", data=b"test movie"):
        p = self.inbox / name
        p.write_bytes(data)
        return p


class Workflow(Isolated):
    def setUp(self):
        super().setUp()
        self.mock(queue, "wait_ready", side_effect=queue.inspect_file)
        self.auth = self.mock(queue, "check")
        self.sent = self.mock(queue, "upload", return_value="example")

    def process(self, path, **kwargs):
        queue.process(self.admin, path, **kwargs)

    def test_extensions(self):
        for name in ("Mon segment préféré.MOV", "a.Mp4", "A.mov", "a.mp4"):
            self.assertTrue(queue.eligible(Path(name)))
        for name in ("a.mov.tmp", ".temp.mp4", "a.segment1.mov", "a.part.MP4",
                     "a.tmp.mov", "a.sb-123.mp4", "file.jpg"):
            self.assertFalse(queue.eligible(Path(name)))

    def test_reject_foreign_paths_and_symlinks(self):
        other = self.root / "external.mp4"
        other.write_bytes(b"untouched")
        with self.assertRaises(Problem):
            self.process(other)
        p = self.inbox / "alias.mp4"
        p.symlink_to(other)
        with self.assertRaises(Problem):
            self.process(p)
        self.assertEqual(other.read_bytes(), b"untouched")
        self.sent.assert_not_called()

    def test_collision_success_and_different_extensions(self):
        self.process(self.video(data=b"old"))
        self.process(self.video(data=b"new"))
        self.process(self.video("Concert.mov", b"alternate"))
        self.assertEqual((self.done / "Concert.MP4").read_bytes(), b"old")
        self.assertEqual((self.done / "Concert (2).MP4").read_bytes(), b"new")
        self.assertEqual((self.done / "Concert.mov").read_bytes(), b"alternate")
        self.assertEqual(self.sent.call_count, 3)

    def test_auth_failure_preserves_both_files(self):
        self.auth.side_effect = Problem("auth", "invalid_grant")
        for data in (b"old", b"new"):
            with self.assertRaises(Problem):
                self.process(self.video(data=data))
        self.assertEqual((self.failed / "Concert.MP4").read_bytes(), b"old")
        self.assertEqual((self.failed / "Concert (2).MP4").read_bytes(), b"new")
        self.assertIn("invalid_grant", self.log.read_text())
        self.sent.assert_not_called()

    def test_dedup_content_across_names_and_repeat_event(self):
        p = self.video()
        self.process(p)
        self.process(p)
        self.process(self.video("renamed.mov"))
        self.assertEqual(self.sent.call_count, 1)
        self.assertEqual(len(list(self.done.iterdir())), 2)

    def test_duplicate_after_archive_failure(self):
        p = self.video()
        with patch.object(queue, "archive", side_effect=Problem("archive")):
            with self.assertRaises(Problem):
                self.process(p)
        self.process(p)
        self.sent.assert_called_once()

    def test_interruption_needs_explicit_review(self):
        def interrupt(stream, path, creds, verify, pending):
            pending()
            raise KeyboardInterrupt
        self.sent.side_effect = interrupt
        p = self.video()
        with self.assertRaises(KeyboardInterrupt):
            self.process(p)
        with self.assertRaises(Problem) as issue:
            self.process(p)
        self.assertEqual(issue.exception.key, "review")
        self.sent.assert_called_once()
        self.sent.side_effect = None
        self.process(self.failed / p.name, retry=True)
        self.assertEqual(self.sent.call_count, 2)
        self.assertTrue((self.done / p.name).exists())

    def test_explicit_rejection_allows_retry(self):
        def reject(stream, path, creds, verify, pending):
            pending()
            raise Problem("rejected", "400")
        self.sent.side_effect = reject
        with self.assertRaises(Problem):
            self.process(self.video())
        self.sent.side_effect = None
        self.process(self.video("retry.mp4"))
        self.assertEqual(self.sent.call_count, 2)

    def test_changed_during_transfer_stays(self):
        def rewrite(stream, path, creds, verify, pending):
            pending()
            path.write_bytes(b"different")
            verify()
        self.sent.side_effect = rewrite
        p = self.video()
        with self.assertRaises(Problem) as problem:
            self.process(p)
        self.assertEqual(problem.exception.key, "changed")
        self.assertEqual(p.read_bytes(), b"different")

    def test_no_sensitive_exception_text(self):
        self.sent.side_effect = RuntimeError("sensitive-example")
        with self.assertRaises(Problem):
            self.process(self.video())
        self.assertNotIn("sensitive-example", self.log.read_text())


class Files(Isolated):
    def test_writer_and_stability(self):
        p = self.video()
        with p.open("ab"):
            self.assertTrue(queue.writing(p))
        self.assertEqual(queue.wait_ready(p, stable=0, interval=0.01, timeout=5),
                         queue.inspect_file(p))

    def test_missing_and_empty(self):
        with self.assertRaises(Problem) as missing:
            queue.wait_ready(self.inbox / "missing.mov")
        self.assertEqual(missing.exception.key, "changed")
        with self.assertRaises(Problem) as empty:
            queue.wait_ready(self.video(data=b""), timeout=0.05, interval=0.01)
        self.assertEqual(empty.exception.key, "timeout")

    def test_exclusive_lock_auto_release(self):
        lock = self.admin / "a.lock"
        with queue.lock(lock) as a, queue.lock(lock) as b:
            self.assertTrue(a)
            self.assertFalse(b)
        with queue.lock(lock) as c:
            self.assertTrue(c)

    def test_crashed_worker_does_not_leave_lock(self):
        path = self.admin / "crash.lock"
        subprocess.run([sys.executable, "-B", "-c",
                        "import sys,fcntl,os; f=open(sys.argv[1],'a'); "
                        "fcntl.flock(f,fcntl.LOCK_EX); os._exit(0)", str(path)], check=True)
        with queue.lock(path) as acquired:
            self.assertTrue(acquired)

    def test_notifications_use_fixed_script(self):
        run = self.mock(subprocess, "run")
        queue.notify(Problem("auth"))
        args = run.call_args.args[0]
        self.assertIn("display notification", args[2])
        self.assertEqual(args[-1], messages.tr("auth"))


class OAuth(Isolated):
    def setUp(self):
        super().setUp()
        self.config = {"client_id": "test", "client_secret": "fixture"}
        (self.admin / "client_secrets.json").write_text(json.dumps({"installed": self.config}))
        self.store = self.admin / auth.STORE

    def test_check_does_not_modify_legacy(self):
        old = self.admin / "youtube-upload-credentials.json"
        old.write_text(json.dumps(dict(self.config, refresh_token="legacy")))
        before = old.stat().st_mtime_ns
        refresh = self.mock(auth, "refresh")
        auth.check(self.admin)
        refresh.assert_called_once_with(self.config, "legacy")
        self.assertEqual(old.stat().st_mtime_ns, before)
        self.assertFalse(self.store.exists())

    def test_no_cross_client(self):
        self.store.write_text(json.dumps({"client_id": "other", "refresh_token": "fixture"}))
        refresh = self.mock(auth, "refresh")
        with self.assertRaises(Problem):
            auth.check(self.admin)
        refresh.assert_not_called()

    def test_incomplete_grant_preserves_previous(self):
        self.store.write_text("unchanged")
        self.mock(auth.httplib2.Http, "request", return_value=(Response({"status": "200"}), b'{}'))
        with self.assertRaises(Problem):
            auth.exchange(self.admin, self.config, "sample", "local", "sample")
        self.assertEqual(self.store.read_text(), "unchanged")

    def test_refresh_and_minimal_storage(self):
        reply = json.dumps(dict(scope=auth.SCOPE, refresh_token="sample", access_token="short",
                                expires_in=3600)).encode()
        post = self.mock(auth.httplib2.Http, "request", return_value=(Response({"status": "200"}), reply))
        auth.exchange(self.admin, self.config, "sample", "local", "sample")
        self.assertEqual(post.call_count, 2)
        self.assertEqual(self.store.stat().st_mode & 0o777, 0o600)
        self.assertEqual(set(json.loads(self.store.read_text())), {"client_id", "refresh_token"})
        self.assertEqual(auth.check(self.admin).granted_scopes, [auth.SCOPE])

    def test_invalid_grant(self):
        self.mock(auth.httplib2.Http, "request", return_value=(
            Response({"status": "400"}), b'{"error":"invalid_grant"}'))
        with self.assertRaises(Problem) as failure:
            auth.refresh(self.config, "sample")
        self.assertEqual(failure.exception.code, "invalid_grant")


class GoogleClient(Isolated):
    def test_private_chunked_request_and_resume(self):
        data = b"x" * (transfer.CHUNK + 1)
        calls = []
        def server(uri, method, body=None, headers=None, **kw):
            calls.append(method)
            if method == "POST":
                spec = json.loads(body)
                self.assertEqual(spec["status"], {"privacyStatus": "private"})
                self.assertEqual(spec["snippet"]["title"], "Été")
                self.assertEqual(parse_qs(urlsplit(uri).query)["notifySubscribers"], ["false"])
                return Response({"status": "200", "location": "https://example.invalid/session"}), b""
            if len(calls) == 2:
                self.assertEqual(len(body.read()), transfer.CHUNK)
                raise TimeoutError
            if len(calls) == 3:
                self.assertIn("bytes */" + str(len(data)), headers.values())
                return Response({"status": "308", "range": f"bytes=0-{transfer.CHUNK-1}"}), b""
            self.assertEqual(body.read(), b"x")
            return Response({"status": "201"}), b'{"id":"ok"}'
        self.mock(transfer.time, "sleep")
        self.mock(transfer.httplib2.Http, "request", side_effect=server)
        result = transfer.upload(io.BytesIO(data), Path("Été.MP4"),
                                 Credentials("test"), Mock(), Mock())
        self.assertEqual(result, "ok")
        self.assertEqual(calls, ["POST", "PUT", "PUT", "PUT"])

    def test_lost_final_response_then_auth_failure_requires_review(self):
        request = Mock(resumable_uri="session")
        request.next_chunk.side_effect = [TimeoutError(), transfer.RefreshError("expired")]
        self.mock(transfer.time, "sleep")
        with self.assertRaises(Problem) as issue:
            transfer.send_chunks(request, Mock())
        self.assertEqual(issue.exception.key, "review")

    def test_lost_final_response_then_server_confirms(self):
        request = Mock(resumable_uri="session")
        request.next_chunk.side_effect = [TimeoutError(), (None, {"id": "confirmed"})]
        self.mock(transfer.time, "sleep")
        self.assertEqual(transfer.send_chunks(request, Mock()), "confirmed")
        self.assertEqual(request.next_chunk.call_count, 2)

    def test_bounded_retries(self):
        request = Mock(resumable_uri="session")
        request.next_chunk.side_effect = TimeoutError
        self.mock(transfer.time, "sleep")
        with self.assertRaises(Problem) as problem:
            transfer.send_chunks(request, Mock())
        self.assertEqual(problem.exception.key, "review")
        self.assertEqual(request.next_chunk.call_count, 6)


class Installation(Isolated):
    def test_install_upgrade_history_and_cli(self):
        (self.admin / ".venv/bin").mkdir(parents=True)
        (self.admin / ".venv/bin/python").symlink_to(sys.executable)
        # Reuse the interpreter in which the test dependencies are installed.
        self.mock(install, "prepare_python", return_value=Path(sys.executable))
        launcher = self.admin / "auto_upload.sh"
        launcher.write_text("old")
        token = self.admin / "youtube-upload-credentials.json"
        token.write_text("preserved")
        p = self.video()
        install.install(self.root)
        install.install(self.root)
        self.assertEqual(token.read_text(), "preserved")
        self.assertTrue(p.exists())
        self.assertEqual(len(list((self.admin / "BACKUPS").glob("*/auto_upload.sh"))), 1)
        version = f"{messages.VERSION} ({messages.BUILD})"
        for arg in ("--version", "--history"):
            output = subprocess.check_output([sys.executable, "-I", "-B", str(self.admin / "ytau.pyz"), arg], text=True)
            self.assertIn(version, output)
        self.assertTrue(os.access(launcher, os.X_OK))
        self.assertIn('${0:A:h}', (self.admin / "Check.command").read_text())

    def test_localizations(self):
        for text in messages.MESSAGES.values():
            self.assertEqual(len(text), 3)
            self.assertTrue(all(t.strip() for t in text))
        for lang, index in [("en", 0), ("fr", 1), ("es", 2), ("de", 0)]:
            with patch.dict(os.environ, YTAU_LANG=lang):
                self.assertEqual(messages.language(), index)
        history = (ROOT / "CHANGELOG.md").read_text()
        for header in ("English", "Français", "Español"):
            self.assertIn(f"### {header}", history)


class Probe(Isolated):
    def setUp(self):
        super().setUp()
        (self.admin / "ytau.pyz").touch()

    def test_roundtrip(self):
        send = self.mock(queue, "upload")
        self.mock(queue.time, "sleep", side_effect=lambda _: queue.process(
            self.admin, next(self.inbox.glob("ytau-probe-*.txt"))))
        queue.probe(self.admin, timeout=1)
        send.assert_not_called()
        self.assertEqual(list(self.inbox.iterdir()), [])

    def test_timeout_removes_only_marker(self):
        real = self.video()
        with self.assertRaises(Problem):
            queue.probe(self.admin, timeout=0)
        self.assertEqual(list(self.inbox.iterdir()), [real])
