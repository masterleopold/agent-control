"""Run the local demo without a model, an API key or a network request."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

cli = Path(__file__).resolve().with_name("agent-control")
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    repo = root / "sample"
    repo.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=tmp, AGENT_CONTROL_HOME=str(root / "state"),
               XDG_CONFIG_HOME=str(root / "xdg"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

    def run(*args):
        return subprocess.check_output(args, cwd=repo, env=env, text=True).strip()

    def control(*args):
        return run(sys.executable, cli, *args)

    run("git", "init", "-q")
    run("git", "-c", "user.name=Demo", "-c", "user.email=demo@example.invalid",
        "commit", "--allow-empty", "-qm", "test: create local demo")
    for client in ("codex", "claude"):
        item = json.loads(control("start", "--client", client))
        (Path(item["work"]) / "notes.txt").write_text(client)
    rows = json.loads(control("list"))
    if len(rows) != 2 or not all(r["conflicts"] for r in rows) or (repo / "notes.txt").exists():
        sys.exit("Demo failed")
    print("Two separate worktrees changed the same path. Source checkout unchanged.")
    print(json.dumps(rows, indent=2))
    page = Path(control("dashboard"))
    if len(sys.argv) == 2:
        with Path(sys.argv[1]).open("xb") as out:
            out.write(page.read_bytes())
        print("Saved", sys.argv[1])
