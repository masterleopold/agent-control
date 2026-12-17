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
    repo = root / "checkout-api"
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
    item = json.loads(control("start", "--require-check"))
    key, work = item["id"], Path(item["work"])
    (work / "total.json").write_text('{"charge": 105}')
    run("git", "-C", work, "add", "--", "total.json")
    run("git", "-C", work, "-c", "user.name=Demo", "-c", "user.email=demo@example.invalid",
        "commit", "-qm", "test: simulate an incorrect total", "--", "total.json")
    decision = json.loads(control("risk", key, "--explain"))
    if decision["risk"] != "medium" or decision["mode"] != "observe" or decision["candidate"] != "high":
        sys.exit("Unexpected risk assessment")
    test = "import json; raise SystemExit(json.load(open('total.json'))['charge'] != 100)"
    result = subprocess.run([sys.executable, cli, "verify", key, "--", sys.executable, "-c", test],
                            cwd=repo, env=env, capture_output=True)
    if result.returncode == 0:
        sys.exit("Incorrect total passed verification")
    control("quarantine", key)
    restored = json.loads(control("recover", key))
    report = json.loads(control("doctor"))
    if (not any(e["event"] == "verification_failed" for e in report["recent"])
            or report["held"] != [key] or (repo / "total.json").exists()
            or (Path(restored["work"]) / "total.json").exists()
            or json.loads((work / "total.json").read_text())["charge"] != 105):
        sys.exit("Recovery checks failed")
    print("Check failed as expected. Session held. Clean base restored. Original work preserved.")
    page = Path(control("dashboard"))
    if len(sys.argv) == 2:
        with Path(sys.argv[1]).open("xb") as out:
            out.write(page.read_bytes())
        print("Saved", sys.argv[1])
