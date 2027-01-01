# YouTube Auto Upload for Mac

This macOS Folder Action was built for a simple reason. Start an export in Final Cut Pro or Compressor, leave the Mac awake, and let the Mac start a private YouTube upload once the file is ready. Everyone who uses this guide needs their own Google Cloud project and desktop client for automation. No shared credentials are distributed here.

**Version 2.0 (build 1)** · [Release notes](CHANGELOG.md) · [Test results](#what-we-verified) · [Google Advanced Protection](#google-advanced-protection) · [Manual upload](#upload-with-youtube-studio) · [Stop the workflow](#stop-the-workflow)

> [!IMPORTANT]
> **January 1, 2027.** Automatic uploads are disabled on the test Mac. Google Advanced Protection blocked both desktop clients tested. For a protected account, use YouTube Studio in a browser. A complete upload with version 2.0 remains unverified.

## What we verified

| Check on macOS | Result | What it establishes |
| --- | --- | --- |
| Clean install and reinstall in an isolated folder | Passed | Version and release history matched the installed files. |
| Folder Action probe | Passed before deactivation | Automator delivered a temporary text file to the worker. |
| 28 offline tests | Passed | Simulated transfers covered private settings, duplicate detection, file changes, retries and recovery from uncertain results. |
| Renewal of the existing authorization | Failed with `invalid_grant` | Google rejected the saved grant. The cause was not established. |
| New consent on a protected account | Blocked with `400 policy_enforced` | Google named Advanced Protection for both **External / Testing** with the account listed as a tester and **Personal** with the creator account. |
| Live end-to-end transfer with 2.0 | Unverified | These checks did not send a video. |

A private transfer succeeded with the earlier implementation in September 2026. Version 2.0 uses a different uploader. The current code requests private visibility, derives the title from the filename and disables subscriber notifications. Verify the destination and actual visibility in Studio before relying on it.

## Google Advanced Protection

If Google displays **Access blocked** and names the **Advanced Protection Program**, stop retrying. This is a Google Account access decision. [Apple’s Advanced Data Protection for iCloud](https://support.apple.com/en-us/108756) is a separate setting.

[Google limits sensitive access to verified third-party apps](https://support.google.com/accounts/answer/7539956?hl=en). [Personal mode](https://support.google.com/cloud/answer/15544987?hl=en) restricts consent to the creator and removes the ordinary OAuth verification requirement and seven-day testing expiry. In our test, the Verification Center confirmed that exemption and Advanced Protection still denied consent.

- **Keep protection enabled.** Use the [browser workflow below](#upload-with-youtube-studio). It uses your normal Google session and needs no credentials from this repository.
- **If you need unattended uploads**, ask Google whether your own client qualifies for [optional OAuth verification](https://support.google.com/cloud/answer/13464323?hl=en) and whether that would satisfy Advanced Protection. We have no confirmed approval route for this Personal client.
- Adding a tester, changing browsers or reinstalling the script cannot override the account policy. Switching an app to production is distinct from approval. Avoid copying browser cookies, sharing credentials or scripting clicks in Studio. [YouTube terms](https://www.youtube.com/static?template=terms)

## Upload with YouTube Studio

1. Export to an **unwatched folder** and wait for the export to finish. If you already installed this workflow, [disable its Folder Action](#stop-the-workflow) first.
2. Open [youtube.com/upload](https://www.youtube.com/upload) in Chrome or another supported browser. Confirm the destination channel, then select the finished video.
3. Review the title, audience and visibility. Select **Private** and save. You can also set [private visibility as the browser upload default](https://support.google.com/youtube/answer/2660027?hl=en). Keep the Mac awake and connected until the transfer finishes. Check processing in Studio.
4. **If the upload stops**, check Studio first. YouTube documents a window of **up to 24 hours** to return to the upload page and select the **same file** to continue. Keep the original unchanged. Do not rely on an automatic restart after losing connectivity. [YouTube upload recovery](https://support.google.com/youtube/answer/4525858?hl=en)

## Before you install

The remaining setup steps are for accounts that can authorize the client. Skip them if you are using YouTube Studio.

You need macOS, Git, Python 3.10 or later, and a Google account that can authorize uploads to the intended channel. Keep the workflow folders on one local volume. Use one channel per installation.

An OAuth desktop client identifies your installation to Google. The account you choose in the browser authorizes access to a channel. Owning a Cloud project alone gives no access to that channel.

- **Personal** is for the single Google account that creates the app. Choose it at creation. Google does not allow conversion from an existing External or Internal app. See [Google Advanced Protection](#google-advanced-protection) before creating a project.
- **External → Testing.** Add the authorizing account under **Audience → Test users**. For this upload permission, Google expires the grant and refresh token after **seven days**. A successful check today does not guarantee access next week. [Audience rules](https://support.google.com/cloud/answer/15549945?hl=en)
- **Internal** limits authorization to accounts in the project's organization. A personal Gmail account outside the organization cannot authorize an internal app. Publishing an external app to production changes who can authorize it. Google reviews sensitive permissions separately. [Verification requirements](https://support.google.com/cloud/answer/13464321?hl=en)

## New installation

1. In [Google Cloud](https://console.cloud.google.com/), select your dedicated project. In **APIs & Services → Library**, enable **YouTube Data API v3**.
2. In **Google Auth Platform**, complete the identity and audience setup. For an external app in testing, add the test account. The [Personal setup](https://support.google.com/cloud/answer/15544987?hl=en) can create a project and desktop client together. If it creates a project, enable the API in that project. In **Data Access**, declare only `https://www.googleapis.com/auth/youtube.upload`.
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

The worker requests 8 MiB chunks and retries certain network and server errors up to five times without progress in the same process. Quitting the worker or restarting macOS loses the session. A pending receipt can require manual review. The browser recovery procedure above applies only to uploads started in YouTube Studio.

A local content fingerprint helps prevent repeat uploads under different names. Confirmed v2 receipts apply across all channels used by that installation. A repeated filename with different content gets a numbered archive name. The original implementation used [tokland/youtube-upload](https://github.com/tokland/youtube-upload). Version 2 uses the Google API client directly.

## If something goes wrong

- **No action.** Check Folder Actions Setup, Downloads access and `--probe`. Add files only after enabling the action.
- **`invalid_grant` during renewal.** Google rejected the saved authorization. It may have expired or been revoked. Check the client, account and audience first. If eligible, run **Connect.command**, then **Check.command**. [Google token expiration](https://developers.google.com/identity/protocols/oauth2#expiration)
- **`400 policy_enforced` naming Advanced Protection.** Stop retries. The account's protection policy blocked consent. See [Google Advanced Protection](#google-advanced-protection) and use [YouTube Studio](#upload-with-youtube-studio).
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

## Privacy

Google receives the OAuth requests, video, title derived from the filename and upload settings. Version 2.0 keeps the client configuration and refresh token in local files. Receipts and logs can contain video IDs and have no automatic expiration. Protect the admin folder, logs and backups. Never share credentials, authorization URLs or raw logs.

## Stop the workflow

1. Finish any active export or transfer. In **Folder Actions Setup** on the Mac, select this installation’s `1 - INBOX` and disable the matching upload workflow. Leave unrelated actions enabled. Check the export destination in Final Cut Pro or Compressor.
2. To retire the workflow permanently, review `1 - INBOX`, `2 - DONE` and `3 - FAILED` for originals. Preserve anything you need before removing the workflow, scripts or folders. Removing receipts also removes duplicate protection.
3. Disabling Automator leaves Google permissions and local credentials in place. Review [Google Account connections](https://myaccount.google.com/connections) before withdrawing any grant. Check for other tools using the same project. Avoid revoking shared access or deleting a shared Cloud project.
4. Once you no longer need a rollback, remove unused client downloads, local token files and private backup copies. Retire only clearly identified, unused OAuth clients in Google Cloud.

## Developer checks

The launcher supports `--version` and `--history`. Messages follow your Mac’s preferred language, with English, French and Spanish available. macOS controls notification delivery.

Run the offline tests on macOS from the repository root. They use isolated folders and simulated Google responses.

```sh
"$HOME/Downloads/YouTube Auto Upload/0 - ADMIN/.venv/bin/python" -B -m unittest discover -s tests -v
```
