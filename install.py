"""Install, update or remove only this standalone CLI."""
import argparse
import hashlib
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
raw = source.read_bytes()
marker = b"# Installed SHA256 "
stamp = marker + hashlib.sha256(raw).hexdigest().encode() + b"\n"
installed = raw.partition(b"\n")[0] + b"\n" + stamp + raw.partition(b"\n")[2]
if args.action == "install":
    if target.exists():
        parser.error("Target already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
else:
    if not target.is_file():
        parser.error("Missing executable")
    lines = target.read_bytes().splitlines(keepends=True)
    if len(lines) < 3 or lines[2] != raw.splitlines(keepends=True)[1]:
        parser.error("Unrecognized executable")
    previous = lines[0] + b"".join(lines[2:])
    if lines[1] != marker + hashlib.sha256(previous).hexdigest().encode() + b"\n":
        parser.error("Modified or legacy installation. Preserve it and install into a new directory.")
if args.action == "uninstall":
    target.unlink()
else:
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        f.write(installed)
        os.fchmod(f.fileno(), 0o755)
    if args.action == "install":
        try:
            os.link(f.name, target)
        finally:
            os.unlink(f.name)
    else:
        os.replace(f.name, target)
print(target)
