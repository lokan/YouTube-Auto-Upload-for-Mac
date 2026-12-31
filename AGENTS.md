# YouTube Auto Upload for Mac

- This repository contains only public macOS scripts and documentation. Keep the installation, media, logs, receipts, backups and Google credentials outside Git.
- Preserve the Automator launcher path. Never post a real video during development or tests without explicit approval.
- Read VERSION and BUILD from ytau/messages.py. Increment the build once per delivery, keep past releases, and add dated English, French and Spanish entries to CHANGELOG.md. Keep all user messages available in those three languages.
- Run the offline suite documented in README.md, compare the installed --version and --history, and inspect git diff --cached before publishing. Report the Folder Action probe, OAuth check and real upload separately.
