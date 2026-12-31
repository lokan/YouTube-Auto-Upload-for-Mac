"""A Folder Action starts one worker for each file. All state stays on this Mac."""
from contextlib import contextmanager
from datetime import datetime
import ctypes
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import time

from auth import check, atomic_json
from messages import Problem, tr
from transfer import upload

TEMP = re.compile(r"(?:[._-](?:tmp|part|partial|crdownload|segments?\d*|sb-.*))$", re.I)


def eligible(path):
    return (not path.name.startswith(".") and path.suffix.lower() in {".mp4", ".mov"}
            and not TEMP.search(path.stem))


def identity(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


def inspect_file(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        raise Problem("changed") from None
    if not stat.S_ISREG(info.st_mode):
        raise Problem("changed")
    return identity(info)


def writing(path):
    result = subprocess.run(["/usr/sbin/lsof", "-nP", "-Fa", "--", str(path)],
                            capture_output=True, timeout=10)
    if result.returncode not in (0, 1) or (result.returncode and result.stderr):
        raise Problem("error")
    return bool({b"aw", b"au"}.intersection(result.stdout.splitlines()))


def wait_ready(path, stable=60, timeout=6*3600, interval=5):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        current = inspect_file(path)
        if current != last:
            last = current
            since = time.monotonic()
        if current[2] and time.monotonic() - since >= stable and not writing(path):
            return current
        time.sleep(interval)
    raise Problem("timeout")


@contextmanager
def lock(path, wait=False):
    # The kernel drops flock on process exit. Never unlink the inode under a waiter.
    with path.open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
        else:
            yield True


def fingerprint(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def archive(path, folder, expected):
    # macOS renamex_np(RENAME_EXCL) atomically moves a file without replacing a peer.
    rename = ctypes.CDLL(None, use_errno=True).renamex_np
    rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    for number in range(1, 10001):
        name = path.name if number == 1 else f"{path.stem} ({number}){path.suffix}"
        dest = folder / name
        if inspect_file(path) != expected:
            raise Problem("changed")
        if rename(os.fsencode(path), os.fsencode(dest), 0x00000004) == 0:
            return dest
        if ctypes.get_errno() != errno.EEXIST:
            raise Problem("archive")
    raise Problem("archive")


def record(logs, path, message, **fields):
    entry = dict(time=datetime.now().astimezone().isoformat(timespec="seconds"),
                 file=path.name, message=str(message), **fields)
    with (logs / "uploads.log").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def notify(message):
    # A constant script receives a separate argument, never a path or a token.
    script = ('on run argv\n'
              'display notification (item 1 of argv) with title "YouTube Auto Upload"\n'
              'end run')
    try:
        subprocess.run(["/usr/bin/osascript", "-e", script, str(message)],
                       capture_output=True, timeout=6)
    except (OSError, subprocess.SubprocessError):
        pass


def transfer(admin, path, stream, verify, receipt, retry, logs):
    previous = json.loads(receipt.read_text()) if receipt.exists() else {}
    if previous.get("id"):
        return "duplicate", previous["id"]
    if retry and previous.get("status") != "pending":
        raise Problem("usage")
    if previous and not retry:
        raise Problem("review")
    creds = check(admin)
    record(logs, path, tr("sending"))

    def pending():
        atomic_json(receipt, {"status": "pending"})

    try:
        video_id = upload(stream, path, creds, verify, pending)
    except Problem as err:
        if err.key in ("auth", "rejected", "network"):
            receipt.unlink(missing_ok=True)
        raise
    atomic_json(receipt, {"status": "done", "id": video_id})
    return "done", video_id


def probe(admin, timeout=45):
    """Ask the installed Folder Action to acknowledge a temporary text file."""
    inbox = admin.parent / "1 - INBOX"
    if inbox.is_symlink() or not (admin / "ytau.pyz").is_file():
        raise Problem("probe_error")
    with tempfile.TemporaryDirectory(prefix="ytau-probe-", dir=admin) as staging:
        folder = Path(staging)
        marker = inbox / (folder.name + ".txt")
        with marker.open("x") as f:
            info = os.fstat(f.fileno())
        try:
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                if (folder / "received").exists():
                    return
                time.sleep(0.25)
            raise Problem("probe_error")
        finally:
            if marker.exists() and os.path.samestat(info, marker.lstat()):
                marker.unlink()


def process(admin, path, retry=False):
    root = admin.parent
    inbox = root / ("3 - FAILED" if retry else "1 - INBOX")
    if path.parent.resolve() != inbox.resolve() or inbox.is_symlink():
        raise Problem("usage")
    if not retry and re.fullmatch(r"ytau-probe-[a-zA-Z0-9_-]+[.]txt", path.name):
        folder = admin / path.stem
        if folder.is_dir() and not folder.is_symlink():
            (folder / "received").touch()
        return
    if not eligible(path):
        if retry:
            raise Problem("usage")
        return
    logs, done, failed = (root / n for n in ("4 - LOGS", "2 - DONE", "3 - FAILED"))
    state = admin / ".upload-state"
    for folder in (state, logs, done, failed):
        if folder.is_symlink():
            raise Problem("error")
        folder.mkdir(mode=0o700, exist_ok=True)
    name = hashlib.sha256(os.fsencode(path.name)).hexdigest()
    with lock(state / f"path-{name}.lock") as acquired:
        if not acquired or not path.exists():
            if retry:
                raise Problem("usage")
            return
        expected = None
        try:
            record(logs, path, tr("waiting"))
            expected = wait_ready(path)

            def verify():
                if inspect_file(path) != expected or identity(os.fstat(stream.fileno())) != expected:
                    raise Problem("changed")

            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
                verify()
                digest = fingerprint(stream)
                verify()
                with lock(state / f"{digest}.lock", wait=True):
                    verify()
                    key, video_id = transfer(admin, path, stream, verify, state / f"{digest}.json",
                                             retry, logs)
                    verify()
            dest = archive(path, done, expected)
            record(logs, path, tr(key), destination=dest.name, video_id=video_id)
        except Exception as exc:
            err = exc if isinstance(exc, Problem) else Problem("error")
            dest = None
            try:
                if not retry and expected and err.key not in ("changed", "archive") and path.exists():
                    dest = archive(path, failed, expected)
            except (OSError, Problem):
                record(logs, path, err)
                err = Problem("archive")
            record(logs, path, err, destination=dest.name if dest else None)
            raise err from None
