"""Install, update or remove only this standalone CLI."""
import argparse
import os
from pathlib import Path
import tempfile

source = Path(__file__).with_name("agent-control").resolve()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("action", choices=("install","update","uninstall"))
parser.add_argument("--bin", type=Path, default=Path.home()/".local/share/agent-control/bin")
args = parser.parse_args()
target = args.bin.expanduser().absolute() / source.name
if target.is_symlink() or target.resolve() == source:
    parser.error("Refusing to replace a link or the source")
if args.action == "install":
    if target.exists():
        parser.error("Target already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
else:
    if not target.is_file() or target.read_bytes().splitlines()[:2] != source.read_bytes().splitlines()[:2]:
        parser.error("Unrecognized executable")
if args.action == "uninstall":
    target.unlink()
else:
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        f.write(source.read_bytes())
        os.fchmod(f.fileno(), 0o755)
    if args.action == "install":
        try:
            os.link(f.name, target)
        finally:
            os.unlink(f.name)
    else:
        os.replace(f.name, target)
print(target)
