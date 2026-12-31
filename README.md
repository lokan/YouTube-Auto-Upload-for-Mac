# YouTube Auto Upload for Mac

Drop a finished MP4 or MOV into a Finder folder. Automator starts a worker, YouTube receives a **private** video, and the original moves to a local archive. No watch service to keep running.

**2.0 (1)** · [Release notes in English, French and Spanish](CHANGELOG.md) · [Google authorization](#connect-your-channel) · [Troubleshooting](#if-something-goes-wrong)

## Install

You need macOS, Python 3.10 or later, and a Google Cloud project with the YouTube Data API v3 enabled. The workflow uses a local disk and expects all its folders on the same volume.

1. In [Google Cloud](https://console.cloud.google.com/), configure the consent screen and create an OAuth client of type **Desktop app**. Download its JSON configuration.
2. In Terminal, run the following commands. The installer uses your existing Python environment if compatible. A new installation creates a virtual environment and installs the dependencies in [requirements.txt](requirements.txt).

```sh
git clone https://github.com/lokan/YouTube-Auto-Upload-for-Mac.git
cd YouTube-Auto-Upload-for-Mac
zsh ./install.command
```

3. In Finder, open `~/Downloads/YouTube Auto Upload/0 - ADMIN`. Put your downloaded file there as `client_secrets.json`. Keep that folder private. In Terminal you can restrict access with the following command.

```sh
chmod 600 "$HOME/Downloads/YouTube Auto Upload/0 - ADMIN/client_secrets.json"
```

**Upgrading from the original guide?** Finish any active exports first. Use the same installer. It preserves the credentials, videos and logs, backs up replaced scripts in `0 - ADMIN/BACKUPS`, and keeps the original launcher path. Skip the Automator setup if the folder action is already enabled. Connect once with the new helper. The installer never scans the inbox for uploads.

## Connect your channel

Double-click **Connect.command** inside `0 - ADMIN`, select the Google account and YouTube channel, then allow uploads. The confirmation page appears after the Mac has tested offline access. Double-click **Check.command** whenever you want to test renewal without sending a video.

The [desktop authorization flow](https://developers.google.com/identity/protocols/oauth2/native-app) uses PKCE and a temporary loopback listener. It asks for [youtube.upload](https://developers.google.com/youtube/data/reference/rest/v3/videos/insert#authorization-scopes). Google may require a new grant, especially for external projects in [Testing](https://developers.google.com/identity/protocols/oauth2#expiration). An access check cannot confirm your channel selection, remaining quota or the outcome of an actual upload.

## Set up Automator once

1. Open Automator and create a **Folder Action** for `~/Downloads/YouTube Auto Upload/1 - INBOX`.
2. Add **Run Shell Script**. Choose `/bin/zsh` and **Pass input as arguments**.
3. Paste this script and save. Enable only one action for this folder.

```zsh
for f in "$@"; do
  "$HOME/Downloads/YouTube Auto Upload/0 - ADMIN/auto_upload.sh" "$f" &
done
```

Run these checks in Terminal before a trip. The first uses a temporary text file to verify the Finder event. The second contacts Google to refresh upload access.

```sh
cd "$HOME/Downloads/YouTube Auto Upload/0 - ADMIN"
./auto_upload.sh --probe
./auto_upload.sh --check
```

## Day to day

| Folder | What happens here |
| --- | --- |
| `0 - ADMIN` | Scripts, local credentials, environment and upload receipts |
| `1 - INBOX` | Drop finished files here. A real video triggers a real upload. |
| `2 - DONE` | YouTube returned an ID, or the same content was already accepted by this installation. |
| `3 - FAILED` | Check the log and YouTube Studio before retrying. |
| `4 - LOGS` | `uploads.log` records local events, filenames and returned video IDs. |

Use **finished exports** when possible. The worker checks size and modification time for at least 60 seconds and looks for open writers. It skips hidden files and common partial-export suffixes. A file can still be incomplete if an exporter closes and later reopens it. After six hours of waiting the worker stops and leaves the source in place.

Files are sent in 8 MiB chunks. Short network interruptions retry within the same process. Closing the lid, quitting the worker or restarting macOS can interrupt a transfer. The app never publishes automatically. Confirm processing and visibility in [YouTube Studio](https://studio.youtube.com/).

A local content fingerprint prevents repeat uploads under different names. Receipts cover only confirmed v2 transfers, across all channels used by that installation. Keep one channel per installation. A repeated filename with different content gets a numbered archive name. The original implementation used [tokland/youtube-upload](https://github.com/tokland/youtube-upload). Version 2 uses the Google API client directly.

## If something goes wrong

- **No action** — check Folder Actions Setup, Downloads access and `--probe`. Add files only after the action is enabled.
- **Google rejects access** — use **Connect.command**, then **Check.command**. Move a failed file back to the inbox only after confirming that it is absent from Studio.
- **Upload unconfirmed** — after an interruption, a local pending receipt blocks another attempt. If Studio has the video, keep the local copy. Only if you have verified it is missing, run the following command with the actual file in `3 - FAILED`. This authorizes a fresh upload.

```sh
cd "$HOME/Downloads/YouTube Auto Upload/0 - ADMIN"
./auto_upload.sh --retry-uncertain "../3 - FAILED/Example.mp4"
```

- **Installation error** — check Python and the virtual environment. From the repository directory you can repair missing dependencies using the command below.

```sh
"$HOME/Downloads/YouTube Auto Upload/0 - ADMIN/.venv/bin/python" -m pip install -r requirements.txt
zsh ./install.command
```

## Privacy and diagnostics

Google receives the OAuth requests, video, title derived from the filename and upload settings. Credentials stay on disk in your admin folder and are sent only to Google for authorization. Do not share that folder or commit personal exports, local logs or backups. macOS controls notification delivery. Errors are also logged. The launcher supports `--version` and `--history`. Messages follow your Mac’s preferred language, with English, French and Spanish available.

Run the offline tests on macOS from the repository root. They use isolated folders and simulated Google responses.

```sh
"$HOME/Downloads/YouTube Auto Upload/0 - ADMIN/.venv/bin/python" -B -m unittest discover -s tests -v
```
