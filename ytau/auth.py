"""OAuth for a desktop client. No credentials in the repository or browser logs."""
import base64
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import tempfile
import time
from urllib.parse import parse_qs, urlencode, urlsplit
import webbrowser

from google.auth.exceptions import RefreshError, TransportError
from google.oauth2.credentials import Credentials
from google_auth_httplib2 import Request
import httplib2

from messages import Problem, tr

SCOPE = "https://www.googleapis.com/auth/youtube.upload"
TOKEN = "https://oauth2.googleapis.com/token"
STORE = "youtube-oauth-v2.json"


def atomic_json(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(value, f)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def client(admin):
    try:
        config = json.loads((admin / "client_secrets.json").read_text())["installed"]
        return {key: config[key] for key in ("client_id", "client_secret")}
    except (ValueError, KeyError, TypeError, OSError):
        raise Problem("client") from None


def refresh(config, token):
    creds = Credentials(None, refresh_token=token, token_uri=TOKEN,
                        scopes=[SCOPE], **config)
    try:
        creds.refresh(Request(httplib2.Http(timeout=25)))
    except RefreshError as exc:
        reason = "invalid_grant" if "invalid_grant" in str(exc) else ""
        raise Problem("auth", reason) from None
    except (OSError, TransportError, httplib2.HttpLib2Error):
        raise Problem("network") from None
    if not creds.token or (creds.granted_scopes is not None and SCOPE not in creds.granted_scopes):
        raise Problem("scope")
    return creds


def check(admin):
    config = client(admin)
    path = admin / STORE
    if not path.exists():
        path = admin / "youtube-upload-credentials.json"
    try:
        saved = json.loads(path.read_text())
        if saved["client_id"] != config["client_id"] or not saved["refresh_token"]:
            raise Problem("auth")
        return refresh(config, saved["refresh_token"])
    except (KeyError, ValueError, TypeError, OSError):
        raise Problem("auth") from None


def exchange(admin, config, code, redirect, verifier):
    body = urlencode(dict(config, code=code, code_verifier=verifier,
                          grant_type="authorization_code", redirect_uri=redirect))
    try:
        status, data = httplib2.Http(timeout=25).request(
            TOKEN, method="POST", body=body, redirections=0,
            headers={"Content-Type": "application/x-www-form-urlencoded"})
    except (OSError, httplib2.HttpLib2Error):
        raise Problem("network") from None
    if status.status != 200:
        raise Problem("denied")
    result = json.loads(data)
    if SCOPE not in result.get("scope", "").split() or not result.get("refresh_token"):
        raise Problem("scope")
    # Keep the last working grant until Google confirms offline access.
    creds = refresh(config, result["refresh_token"])
    atomic_json(admin / STORE, {"client_id": config["client_id"],
                                "refresh_token": creds.refresh_token})


def connect(admin, manual=False, timeout=900):
    config = client(admin)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(32)
    outcome = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            url = urlsplit(self.path)
            if self.headers.get("Host") != host:
                self.send_error(400)
                return
            if url.path == "/start":
                self.send_response(302)
                self.send_header("Location", consent)
            else:
                q = parse_qs(url.query)
                if (url.path != "/oauth2callback" or
                        not hmac.compare_digest(q.get("state", [""])[0].encode(), state.encode())):
                    self.send_error(400)
                    return
                try:
                    if not q.get("code") or "error" in q:
                        raise Problem("denied")
                    exchange(admin, config, q["code"][0], redirect, verifier)
                    outcome.append(None)
                except Problem as err:
                    outcome.append(err)
                except Exception:
                    outcome.append(Problem("error"))
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            if outcome:
                message = str(outcome[0]) if outcome[0] else tr("saved")
                page = ('<!doctype html><meta charset="utf-8"><title>YouTube Auto Upload</title>'
                        '<script>history.replaceState(null,"","/finished")</script>'
                        '<main><h1>YouTube Auto Upload</h1><p>' + message + '</p></main>')
                self.wfile.write(page.encode())

    class Server(HTTPServer):
        def get_request(self):
            sock, addr = super().get_request()
            sock.settimeout(4)
            return sock, addr

        def handle_error(self, *args):
            pass  # Never print callback URLs or codes.

    with Server(("127.0.0.1", 0), Handler) as server:
        server.timeout = 1
        host = f"127.0.0.1:{server.server_port}"
        redirect = f"http://{host}/oauth2callback"
        consent = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
            "client_id": config["client_id"], "redirect_uri": redirect, "scope": SCOPE,
            "state": state, "access_type": "offline", "response_type": "code",
            "prompt": "select_account consent", "code_challenge": challenge,
            "code_challenge_method": "S256"})
        start = f"http://{host}/start"
        print(tr("connect"), start, flush=True)
        if not manual:
            webbrowser.open_new_tab(start)
        until = time.monotonic() + timeout
        while not outcome and time.monotonic() < until:
            server.handle_request()
        if not outcome:
            raise Problem("denied")
        if outcome[0]:
            raise outcome[0]
