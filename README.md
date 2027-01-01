# YouTube Auto Upload for Mac

A macOS Folder Action for sending finished MP4 and MOV exports to YouTube. Once connected, the Mac requests a **private** upload, uses the filename as the title and turns off subscriber notifications. You decide when to publish in [YouTube Studio](https://studio.youtube.com/).

**2.0 (1)** · [Release notes](CHANGELOG.md) · [Google account requirements](#before-you-install) · [Troubleshooting](#if-something-goes-wrong)

> [!IMPORTANT]
> **Validation status · January 1, 2027.** A clean installation, the local folder trigger and 28 offline tests have passed. A real upload with this version still needs confirmation. In our test, Google Advanced Protection blocked authorization for an unverified desktop client, even with the account listed as a test user. Keep a manual upload option available until you have verified your own setup.

## Before you install

You need macOS, Git, Python 3.10 or later, and a Google account that can authorize uploads to the intended channel. Keep the workflow folders on one local volume. Use one channel per installation.

The public code includes no shared Google credentials. An OAuth desktop client identifies your installation to Google. The account you choose in the browser authorizes access to a channel. Owning a Cloud project alone gives no access to that channel.

- **Google Advanced Protection.** Google can block an unverified app from accessing sensitive data, including at the test stage. If you see `400 policy_enforced` naming Advanced Protection, stop and use YouTube Studio. Keep the protection enabled. Reinstalling the script or repeatedly reconnecting will not change Google's decision. [Google's explanation](https://support.google.com/accounts/answer/7539956?hl=en)
- **External → Testing.** Add the authorizing account under **Audience → Test users**. For this upload permission, Google expires the grant and refresh token after **seven days**. A successful check today does not guarantee access next week. [Audience rules](https://support.google.com/cloud/answer/15549945?hl=en)
- **Internal** limits authorization to accounts in the project's organization. A personal Gmail account outside the organization cannot authorize an internal app. Publishing an external app to production changes who can authorize it. Google reviews sensitive permissions separately. [Verification requirements](https://support.google.com/cloud/answer/13464321?hl=en)

## New installation

1. In [Google Cloud](https://console.cloud.google.com/), select your dedicated project. In **APIs & Services → Library**, enable **YouTube Data API v3**.
2. In **Google Auth Platform**, complete the app identity and choose the audience appropriate to the authorizing account. For an external app in testing, add the test account. In **Data Access**, declare only `https://www.googleapis.com/auth/youtube.upload`.
3. Check **Clients** for an existing **Desktop app** client for this workflow. If you need a new one, create it and download its JSON before closing the dialog. Keep it private.
4. In Terminal, run the following from the directory where you want the source code. The scripts and virtual environment are installed separately in `~/Downloads/YouTube Auto Upload/0 - ADMIN`.

```sh
git clone https://github.com/lokan/YouTube-Auto-Upload-for-Mac.git
cd YouTube-Auto-Upload-for-Mac
zsh ./install.command
```

5. In Finder, move the downloaded JSON into `0 - ADMIN` and name it `client_secrets.json`. If a file already exists there, stop and follow the upgrade instructions. Restrict access to your account.

```sh
chmod 600 "$HOME/Downloads/YouTube Auto Upload/0 - ADMIN/client_secrets.json"
```

## Upgrading an existing installation

Finish active exports and transfers. Keep new videos out of the watched folder during the upgrade. Preserve your existing configuration and authorization files in a private location outside the repository. Never attach them to a support request.

Run `zsh ./install.command` from the updated source directory. The installer backs up replaced scripts and documentation under `0 - ADMIN/BACKUPS`. It leaves credentials, logs and media in place. **It does not back up a client JSON you replace manually.** An existing virtual environment must already have the required dependencies. See [installation errors](#if-something-goes-wrong) if it does not.

Keep the existing Folder Action if it already runs the launcher below. Run **Check.command** before reconnecting. Version 2 uses `youtube-oauth-v2.json` when present. Otherwise it can use `youtube-upload-credentials.json` from the admin folder if it matches the configured client. A refresh token belongs to the client that obtained it. Switching clients requires new consent.

## Connect your channel

Double-click **Connect.command** in `0 - ADMIN`. Review the account, channel and permission shown by Google. Choose the intended channel if prompted. Google may describe `youtube.upload` as “Manage your YouTube videos”. The script requests offline access so it can refresh the authorization when an export finishes.

The [desktop authorization flow](https://developers.google.com/identity/protocols/oauth2/native-app) uses PKCE and a temporary loopback listener. On success, the Mac checks renewal before saving the new refresh token. Double-click **Check.command** to test renewal again without sending a video.

## Set up Automator once

1. In Automator, create a **Folder Action** for `~/Downloads/YouTube Auto Upload/1 - INBOX`.
2. Add **Run Shell Script**. Choose `/bin/zsh` and **Pass input as arguments**.
3. Paste this script and save. Enable only one action for this folder.

```zsh
for f in "$@"; do
  "$HOME/Downloads/YouTube Auto Upload/0 - ADMIN/auto_upload.sh" "$f" &
done
```

## Verify each step

Run the following checks separately in Terminal. Neither command sends a video.

```sh
cd "$HOME/Downloads/YouTube Auto Upload/0 - ADMIN"
./auto_upload.sh --probe
./auto_upload.sh --check
```

| Check | What success confirms | What remains to verify |
| --- | --- | --- |
| `--probe` | Automator delivered a temporary text file to the worker. | Google authorization and upload |
| `--check` | Google renewed the configured authorization. | Channel, quota and upload |
| A real private upload | YouTube returned an ID for a new file. | Correct channel, visibility and processing in Studio |

**A file placed in `1 - INBOX` can start a real transfer.** For an end-to-end test, use a short, non-sensitive video you own and intend to upload. Keep the Mac awake. Check the original in `2 - DONE` and confirm the channel, **Private** setting and processing result in [YouTube Studio](https://studio.youtube.com/). A duplicate can move to `2 - DONE` without creating another video.

## Day to day

| Folder | Contents |
| --- | --- |
| `0 - ADMIN` | Scripts, local credentials, environment and upload receipts |
| `1 - INBOX` | Finished files selected for private upload |
| `2 - DONE` | Originals after acceptance or duplicate detection |
| `3 - FAILED` | Files to review before any retry |
| `4 - LOGS` | Local event log, filenames and returned video IDs |

Use finished exports. The worker checks size and modification time for at least 60 seconds and looks for open writers. It skips hidden files and common partial-export suffixes. A file can still be incomplete if an exporter closes and later reopens it. After six hours of waiting, the worker stops and leaves the source in place.

Files are sent in 8 MiB chunks. Short network interruptions are retried within the same process. Sleep, quitting the worker or restarting macOS can interrupt a transfer.

A local content fingerprint helps prevent repeat uploads under different names. Confirmed v2 receipts apply across all channels used by that installation. A repeated filename with different content gets a numbered archive name. The original implementation used [tokland/youtube-upload](https://github.com/tokland/youtube-upload). Version 2 uses the Google API client directly.

## If something goes wrong

- **No action.** Check Folder Actions Setup, Downloads access and `--probe`. Add files only after enabling the action.
- **`invalid_grant` during renewal.** Google rejected the saved authorization. It may have expired or been revoked. Check the client, account and audience first. If eligible, run **Connect.command**, then **Check.command**. [Google token expiration](https://developers.google.com/identity/protocols/oauth2#expiration)
- **`400 policy_enforced` naming Advanced Protection.** Stop retries. The account's protection policy blocked consent. Adding a test user alone cannot resolve this. See [account requirements](#before-you-install).
- **`admin_policy_enforced`.** Ask the Workspace administrator about the specific policy. [Google authorization errors](https://support.google.com/accounts/answer/16668185?hl=en)
- **Upload unconfirmed.** Check Studio before any retry. After an interruption, a pending receipt can block another attempt. If Studio has the video, keep the local copy. Only if you have verified the video is missing and a pending receipt exists, use the actual filename below. This authorizes a fresh upload.

```sh
cd "$HOME/Downloads/YouTube Auto Upload/0 - ADMIN"
./auto_upload.sh --retry-uncertain "../3 - FAILED/Example.mp4"
```

- **Installation errors.** For an existing compatible virtual environment with missing dependencies, run the following from the repository directory.

```sh
"$HOME/Downloads/YouTube Auto Upload/0 - ADMIN/.venv/bin/python" -m pip install -r requirements.txt
zsh ./install.command
```

## Privacy and diagnostics

Google receives the OAuth requests, video, title derived from the filename and upload settings. Version 2.0 keeps the client configuration and refresh token in local files. Receipts and logs can contain video IDs and have no automatic expiration. Protect the admin folder, logs and backups. Never share credentials, authorization URLs or raw logs.

To stop automatic uploads, disable the Folder Action. To withdraw access, use [Google Account connections](https://myaccount.google.com/connections). Revocation leaves previously uploaded videos on YouTube. Review local files separately. Removing receipts also removes duplicate protection.

The launcher supports `--version` and `--history`. Messages follow your Mac’s preferred language, with English, French and Spanish available. macOS controls notification delivery.

Run the offline tests on macOS from the repository root. They use isolated folders and simulated Google responses.

```sh
"$HOME/Downloads/YouTube Auto Upload/0 - ADMIN/.venv/bin/python" -B -m unittest discover -s tests -v
```
