"""The installed entry point runs under the virtual environment's isolated Python."""
import logging
import os
from pathlib import Path
import sys

from messages import BUILD, VERSION, Problem, tr

ADMIN = Path(__file__).resolve().parent.parent


def main(args):
    os.umask(0o077)
    logging.disable(logging.CRITICAL)  # API libraries can include sensitive URLs.
    if args == ["--version"]:
        print(f"{VERSION} ({BUILD})")
        return 0
    if args == ["--history"]:
        print((ADMIN / "CHANGELOG.md").read_text())
        return 0
    if args == ["--help"] or not args:
        print(tr("usage"))
        return 0 if args else 2
    try:
        from auth import connect, check
        from queue_files import process, notify, probe
    except ImportError:
        print(tr("python"), file=sys.stderr)
        return 2
    try:
        if args == ["--check"]:
            check(ADMIN)
            print(tr("check"))
        elif args == ["--probe"]:
            probe(ADMIN)
            print(tr("probe_ok"))
        elif args == ["--connect"]:
            connect(ADMIN)
            print(tr("saved"))
        elif len(args) == 1 and not args[0].startswith("-"):
            process(ADMIN, Path(args[0]).absolute())
        elif len(args) == 2 and args[0] == "--retry-uncertain":
            process(ADMIN, Path(args[1]).absolute(), retry=True)
        else:
            raise Problem("usage")
    except Exception as exc:
        error = exc if isinstance(exc, Problem) else Problem("error")
        print(error, file=sys.stderr)
        if args[0] not in ("--connect", "--check", "--probe") and error.key != "usage":
            notify(error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
