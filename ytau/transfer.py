"""One private video per resumable session. Never retry by creating another video."""
import http.client
import re
import time

from google.auth.exceptions import RefreshError, TransportError
from google_auth_httplib2 import AuthorizedHttp
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseUpload
import httplib2

from messages import Problem

CHUNK = 8 * 1024 * 1024
NETWORK = (OSError, TransportError, httplib2.HttpLib2Error, http.client.HTTPException)


def upload(stream, path, creds, verify, before_send):
    transport = httplib2.Http(timeout=120)
    # A resumable PUT uses 308 for progress, not an HTTP redirect.
    transport.redirect_codes = transport.redirect_codes - {308}
    http = AuthorizedHttp(creds, http=transport)
    try:
        service = build("youtube", "v3", http=http, cache_discovery=False, static_discovery=True)
        title = re.sub(r"[<>\x00-\x1f]", " ", path.stem).strip()[:100] or "Video"
        mime = "video/quicktime" if path.suffix.lower() == ".mov" else "video/mp4"
        stream.seek(0)
        media = MediaIoBaseUpload(stream, mimetype=mime, chunksize=CHUNK, resumable=True)
        request = service.videos().insert(
            part="snippet,status", notifySubscribers=False,
            body={"snippet": {"title": title}, "status": {"privacyStatus": "private"}},
            media_body=media)
        verify()
        before_send()
        return send_chunks(request, verify)
    finally:
        transport.close()


def send_chunks(request, verify):
    failures = 0
    progress = 0
    uncertain = False
    while True:
        verify()
        try:
            status, result = request.next_chunk(num_retries=0)
        except RefreshError:
            raise Problem("review" if uncertain else "auth") from None
        except HttpError as error:
            code = int(error.resp.status)
            if code == 401:
                raise Problem("review" if uncertain else "auth") from None
            if code not in (408, 429, 500, 502, 503, 504):
                # An expired upload session can also mean the final response was lost.
                key = "review" if uncertain or (code in (404, 410) and request.resumable_uri) else "rejected"
                raise Problem(key, str(code)) from None
        except NETWORK:
            pass
        else:
            if result is not None:
                if not result.get("id"):
                    raise Problem("review")
                return result["id"]
            if status and status.resumable_progress > progress:
                uncertain = False
                progress = status.resumable_progress
                failures = 0
                continue
        uncertain = bool(request.resumable_uri)
        failures += 1
        if failures > 5:
            raise Problem("review" if request.resumable_uri else "network")
        # next_chunk asks for the server offset after a transport error.
        time.sleep(2 ** failures)
