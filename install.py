"""Install into the standard watch folder without scanning or uploading any media."""
from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE / "ytau"))
from messages import BUILD, VERSION, Problem, tr

MODULES = ("__main__.py", "auth.py", "messages.py", "queue_files.py", "transfer.py")
WRAPPER = '''#!/bin/zsh -f
exec "${{0:A:h}}/auto_upload.sh" --{cmd}
'''
RECONNECT = '''#!/usr/bin/env python3
from pathlib import Path
import os
launcher = str(Path(__file__).resolve().with_name("auto_upload.sh"))
os.execv(launcher, [launcher, "--connect"])
'''


def prepare_python(admin):
    env = admin / ".venv"
    python = env / "bin/python"
    if not env.exists():
        subprocess.run([sys.executable, "-I", "-m", "venv", str(env)], check=True)
        subprocess.run([str(python), "-I", "-m", "pip", "install", "-r",
                        str(SOURCE / "requirements.txt")], check=True)
    return python


def install(root):
    root.mkdir(exist_ok=True, parents=True)
    admin = root / "0 - ADMIN"
    for name in ("0 - ADMIN", "1 - INBOX", "2 - DONE", "3 - FAILED", "4 - LOGS"):
        folder = root / name
        if folder.is_symlink():
            raise Problem("error")
        folder.mkdir(exist_ok=True, mode=0o700)
    python = prepare_python(admin)
    with tempfile.TemporaryDirectory(dir=admin) as staging:
        target = Path(staging)
        package = target / "ytau.pyz"
        with ZipFile(package, "w") as archive:
            for module in MODULES:
                archive.write(SOURCE / "ytau" / module, module)
        # Import everything before switching the launcher. No connection or upload.
        subprocess.run([str(python), "-I", "-B", "-c",
                        "import sys; sys.path.insert(0, sys.argv[1]); import queue_files, auth",
                        str(package)], check=True)
        for action in ("Connect", "Check"):
            (target / f"{action}.command").write_text(WRAPPER.format(cmd=action.lower()))
        (target / "reauthorize.py").write_text(RECONNECT)
        for name in ("CHANGELOG.md", "auto_upload.sh"):
            shutil.copyfile(SOURCE / name, target / name)
        files = sorted(target.iterdir(), key=lambda p: p.name == "auto_upload.sh")
        changed = []
        backup = admin / "BACKUPS" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        for src in files:
            dest = admin / src.name
            src.chmod(0o700 if src.suffix in {".command", ".sh", ".py"} else 0o600)
            if dest.is_symlink():
                raise Problem("error")
            if dest.exists():
                if dest.read_bytes() == src.read_bytes() and dest.stat().st_mode == src.stat().st_mode:
                    continue
                backup.mkdir(parents=True, mode=0o700, exist_ok=True)
                shutil.copy2(dest, backup / src.name)
            changed.append((src, dest))
        for src, dest in changed:
            os.replace(src, dest)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        install(Path.home() / "Downloads" / "YouTube Auto Upload")
    except subprocess.CalledProcessError:
        sys.exit(tr("python"))
    except (Problem, OSError):
        sys.exit(tr("error"))
    print(f"YouTube Auto Upload {VERSION} ({BUILD})", tr("installed"))
