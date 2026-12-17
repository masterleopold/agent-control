import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "agent-control"


class Sessions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.repo = self.base / "demo & sample"
        self.repo.mkdir()
        self.state = self.base / "state"
        self.env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(HOME=str(self.base), AGENT_CONTROL_HOME=str(self.state),
                        XDG_CONFIG_HOME=str(self.base / "xdg"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.git(self.repo, "init", "-q")
        self.git(self.repo, "config", "user.name", "Fixture")
        self.git(self.repo, "config", "user.email", "fixture@example.invalid")
        (self.repo / ".gitignore").write_text("cache/\n")
        self.commit(self.repo, ".gitignore")
        (self.repo / "original").write_text("keep")
        self.bin = self.base / "bin"
        self.bin.mkdir()
        for name in ("codex","claude"):
            path = self.bin / name
            path.write_text('#!/bin/sh\nprintf "%s" "${0##*/}" > client\n')
            path.chmod(0o755)
        self.env["PATH"] = str(self.bin) + os.pathsep + self.env["PATH"]

    def git(self, repo, *args):
        return subprocess.check_output(["git", "-C", repo, *args], env=self.env)

    def commit(self, repo, name):
        self.git(repo, "add", "--", name)
        self.git(repo, "commit", "-qm", "test: create fixture", "--", name)

    def cli(self, *args, fail=False, data=None):
        proc = subprocess.run([sys.executable, CLI, *args], cwd=self.repo, env=self.env,
                              capture_output=True, text=True, input=data, timeout=15)
        self.assertEqual(bool(proc.returncode), fail, proc.stderr)
        return proc.stderr if fail else proc.stdout

    def start(self, *args):
        item = json.loads(self.cli("start", *args))
        return item["id"], Path(item["work"])

    def test_isolation_and_handoff(self):
        key, work = self.start("--launch")
        self.assertFalse((work / "original").exists())
        self.assertEqual((work / "client").read_text(), "codex")
        self.cli("resume", key, "--client", "claude")
        self.assertEqual((work / "client").read_text(), "claude")
        self.assertEqual(json.loads(self.cli("suggest"))["id"], key)
        self.cli("finish", key, fail=True)
        self.commit(work, "client")
        branch = self.cli("finish", key).strip()
        self.assertEqual(self.git(self.repo, "show", branch + ":client"), b"claude")
        self.cli("cleanup", key)
        self.assertFalse(work.exists())
        self.assertFalse((self.repo / "client").exists())
        self.assertEqual((self.repo / "original").read_text(), "keep")

    def test_overlap(self):
        a, left = self.start()
        b, right = self.start()
        (left / "name").write_text("left")
        self.commit(left, "name")
        (right / "NAME").write_text("right")
        self.assertEqual(json.loads(self.cli("status", a))["conflicts"], {b:1})
        self.cli("finish", a, fail=True)
        self.assertEqual((right / "NAME").read_text(), "right")

    def test_source_changes(self):
        key, work = self.start()
        (work / "original").write_text("proposal")
        self.commit(work, "original")
        self.assertIn("source", self.cli("finish", key, fail=True))

    def test_dependency_and_pause(self):
        a, _ = self.start()
        b, _ = self.start("--after", a)
        self.cli("resume", b, fail=True)
        self.cli("pause")
        self.cli("start", fail=True)
        self.cli("finish", a, fail=True)
        self.cli("unpause")
        self.cli("finish", a)
        self.cli("resume", b)

    def test_cleanup_protects_ignored(self):
        key, work = self.start()
        self.cli("finish", key)
        (work / "cache").mkdir()
        (work / "cache/local").write_text("keep")
        self.cli("cleanup", key, fail=True)
        self.assertTrue((work / "cache/local").exists())

    def test_private_hook_and_html(self):
        key, _ = self.start()
        self.env["AGENT_CONTROL_SESSION"] = key
        self.cli("hook", data=json.dumps(dict(hook_event_name="PreToolUse", tool_use_id="private-id",
                                              tool_input={"command":"private-message"})))
        text = (self.state / "audit.jsonl").read_text()
        self.assertIn("PreToolUse", text)
        self.assertNotIn("private", text)
        self.cli("hook", data="{}", fail=True)
        page = Path(self.cli("dashboard").strip()).read_text()
        self.assertEqual(page.count("</section>"), 1)
        self.assertEqual(page.split("</section>")[0].count("<strong>"), 4)
        self.assertIn("demo &amp; sample", page)
        self.assertNotIn(str(self.base), page)
        self.assertNotIn("<script", page)

    def test_check_retains_lock_after_parent_exit(self):
        key, work = self.start()
        check = """import time
from pathlib import Path
Path('started').touch()
for _ in range(300):
    if Path('stop').exists():
        break
    time.sleep(0.05)
Path('done').touch()
"""
        with subprocess.Popen([sys.executable, CLI, "verify", key, "--", sys.executable, "-c", check],
                              cwd=self.repo, env=self.env) as parent:
            try:
                for _ in range(200):
                    if (work / "started").exists():
                        break
                    time.sleep(0.05)
                self.assertTrue((work / "started").exists())
                parent.kill()
                parent.wait(timeout=5)
                self.cli("resume", key, fail=True)
                self.assertFalse((work / "client").exists())
            finally:
                (work / "stop").touch()
                for _ in range(100):
                    if (work / "done").exists():
                        break
                    time.sleep(0.05)
                self.assertTrue((work / "done").exists())

    def test_commit_bound_verification(self):
        key, work = self.start("--require-check")
        self.cli("verify", key)
        self.cli("finish", key, fail=True)
        self.cli("verify", key, "--", sys.executable, "-c", "pass")
        (work / "a").write_text("new")
        self.commit(work, "a")
        self.cli("finish", key, fail=True)
        self.cli("verify", key, sys.executable, "-c", "pass")
        self.cli("verify", key, sys.executable, "-c", "exit(1)", fail=True)
        self.cli("finish", key, fail=True)
        self.cli("verify", key, sys.executable, "-c", "pass")
        self.cli("finish", key, fail=True)
        self.cli("finish", key, "--approve", "deadbeef", fail=True)
        self.cli("finish", key, "--approve", self.git(work, "rev-parse", "HEAD").decode().strip())

    def test_recovery_preserves_work_and_policy(self):
        key, work = self.start("--require-check")
        (work / "notes").write_text("unfinished")
        (self.repo / "later").write_text("later")
        self.commit(self.repo, "later")
        self.cli("recover", key, fail=True)
        self.cli("quarantine", key)
        self.cli("resume", key, fail=True)
        self.cli("finish", key, fail=True)
        self.assertIsNone(json.loads(self.cli("suggest")))
        item = json.loads(self.cli("recover", key))
        self.assertFalse((Path(item["work"]) / "later").exists())
        self.assertEqual((work / "notes").read_text(), "unfinished")
        self.cli("finish", item["id"], fail=True)
        self.assertEqual(json.loads(self.cli("measure"))["recovery_samples"], 1)
        new = Path(item["work"])
        (new / "notes").write_text("recovered")
        self.commit(new, "notes")
        self.cli("verify", item["id"], sys.executable, "-c", "pass")
        self.cli("finish", item["id"], "--approve", self.git(new, "rev-parse", "HEAD").decode().strip())
        self.cli("release", key)
        self.assertFalse(json.loads(self.cli("status", key))["held"])

    def test_audit_integrity_and_legacy(self):
        import hashlib
        key, _ = self.start()
        path = self.state / "audit.jsonl"
        head = self.state / "audit.sha256"
        original = path.read_bytes()
        head.unlink()
        self.cli("doctor", fail=True)
        self.cli("baseline", "--trust-sha256", "wrong", fail=True)
        self.cli("baseline", "--trust-sha256", hashlib.sha256(original).hexdigest())
        self.cli("doctor")
        path.write_bytes(original)
        self.cli("resume", key, fail=True)
        self.assertEqual(json.loads(self.cli("status", key))["phase"], "ready")
        self.cli("finish", key, fail=True)
        self.cli("doctor", fail=True)
        self.assertIn("unverified", Path(self.cli("dashboard").strip()).read_text().lower())
        self.cli("baseline", "--trust-sha256", hashlib.sha256(original).hexdigest(), fail=True)

    def test_verification_waits_for_dependencies(self):
        first, _ = self.start()
        second, work = self.start("--after", first)
        self.cli("verify", second, sys.executable, "-c", "open('ran', 'w')", fail=True)
        self.assertFalse((work / "ran").exists())
        self.cli("finish", first)
        self.cli("verify", second, sys.executable, "-c", "pass")

    def test_hook_reconciliation(self):
        key, _ = self.start()
        self.env["AGENT_CONTROL_SESSION"] = key
        self.cli("doctor", "--expect-hooks", fail=True)
        for event in ("PreToolUse", "PostToolUse"):
            self.cli("hook", data=json.dumps(dict(hook_event_name=event, tool_use_id="case")))
            if event == "PreToolUse":
                self.cli("doctor", fail=True)
        report = json.loads(self.cli("doctor"))
        self.assertEqual((report["hooks"], report["gaps"]), (2, 0))
        self.assertNotIn("case", str(report))
        self.assertEqual(len(report["daily"]), 7)
        self.cli("doctor", "--expect-hooks")
        self.cli("resume", key)
        self.cli("doctor", "--expect-hooks", fail=True)

    def test_anchor_detects_rewritten_history(self):
        import hashlib
        key, _ = self.start()
        anchor = json.loads(self.cli("audit"))["anchor"]
        self.cli("verify", key)
        self.cli("doctor", "--anchor", anchor)
        path = self.state / "audit.jsonl"
        raw = path.read_bytes().replace(b"creating", b"modified")
        path.write_bytes(raw)
        (self.state / "audit.sha256").write_text(hashlib.sha256(raw).hexdigest())
        self.cli("audit")
        self.cli("audit", "--anchor", anchor, fail=True)
        self.cli("finish", key, "--anchor", anchor, fail=True)
        page = Path(self.cli("dashboard", "--anchor", anchor).strip()).read_text()
        self.assertIn("Saved audit anchor", page)
        self.assertIn("Unverified", page)
        self.cli("watch", "--anchor", anchor, "--count", "1", fail=True)

    def test_watch_checks_history_without_worktree(self):
        self.cli("watch", "--count", "1", fail=True)
        key, work = self.start()
        work.rename(work.with_name("offline"))
        samples = self.cli("watch", "--interval", "1", "--count", "2").splitlines()
        self.assertEqual([json.loads(s)["sample"] for s in samples], [1, 2])
        self.assertEqual(json.loads(samples[1])["anchor"], json.loads(self.cli("audit"))["anchor"])
        self.cli("doctor", fail=True)
        self.cli("watch", "--count", "1", "--expect-hooks", fail=True)
        self.cli("audit", "--anchor", "bad", fail=True)

    def test_intermediate_secret_path_blocks_approval(self):
        key, work = self.start()
        self.git(work, "mv", ".gitignore", "fixture.KEY")
        self.git(work, "commit", "-qm", "test: simulate a restricted path", "--", ".gitignore", "fixture.KEY")
        self.git(work, "mv", "fixture.KEY", ".gitignore")
        self.git(work, "commit", "-qm", "test: restore name", "--", ".gitignore", "fixture.KEY")
        tip = self.git(work, "rev-parse", "HEAD").decode().strip()
        self.assertEqual(json.loads(self.cli("risk", key))["risk"], "critical")
        self.assertIn("secret path", self.cli("finish", key, "--approve", tip, fail=True))
        self.assertFalse(self.git(work, "branch", "--list", "agent-control/" + key))

    def test_protected_handoff_requires_exact_tip(self):
        key, work = self.start()
        folder = work / "src" / "auth"
        folder.mkdir(parents=True)
        (folder / "sample").write_text("fixture")
        self.commit(work, "src/auth/sample")
        self.assertIn("Protected path", self.cli("finish", key, fail=True))
        tip = self.git(work, "rev-parse", "HEAD").decode().strip()
        self.cli("finish", key, "--approve", tip)

    def test_guard_and_observer_are_distinct(self):
        key, _ = self.start()
        self.env["AGENT_CONTROL_SESSION"] = key
        event = dict(hook_event_name="PreToolUse", tool_name="ExampleTool", tool_use_id="private")
        def guarded(data):
            result = subprocess.run([sys.executable, CLI, "guard", "--deny-tool", "exampletool"],
                                    cwd=self.repo, env=self.env, input=json.dumps(data),
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 2, result.stderr)
        import fcntl
        guarded(event)
        guarded({})
        folder = self.state / key
        state = folder / "state.json"
        original = state.read_text()
        self.state.chmod(0o755)
        try:
            guarded(event)
        finally:
            self.state.chmod(0o700)
        with (folder / "lock").open("a") as lease:
            fcntl.flock(lease, fcntl.LOCK_EX)
            allowed = dict(event, tool_name="Read")
            for phase in ("ready", "creating", "setup_failed", "unknown", "finished"):
                state.write_text(json.dumps(dict(json.loads(original), phase=phase)))
                guarded(allowed)
            state.write_text("[]")
            guarded(allowed)
            state.write_text(json.dumps(dict(json.loads(original), phase="running")))
            guarded(event)
            cfg = self.state / "policy.json"
            cfg.write_text('{"deny_tools":["read"]}')
            guarded(allowed)
            cfg.unlink()
            self.cli("guard", data=json.dumps(allowed))
            self.cli("hook", data=json.dumps(dict(allowed, hook_event_name="PostToolUse")))
            self.cli("pause")
            guarded(allowed)
            self.cli("unpause")
            self.cli("quarantine", key)
            guarded(allowed)
            self.cli("release", key)
        guarded(allowed)
        state.write_text(original)
        self.assertNotIn("private", (self.state / "audit.jsonl").read_text())
        self.assertEqual(json.loads(self.cli("doctor"))["gaps"], 0)

    def test_policy_anchor_file_and_additive_paths(self):
        key, work = self.start()
        anchor = self.base / "trusted"
        anchor.write_text(json.loads(self.cli("audit"))["anchor"] + "\n")
        cfg = self.state / "policy.json"
        cfg.write_text(json.dumps(dict(anchor_file=str(anchor), protected_dirs=["カ\u3099ード"])))
        (work / "ガード").mkdir()
        (work / "ガード/sample").write_text("fixture")
        self.commit(work, "ガード/sample")
        self.assertIn("Protected path", self.cli("finish", key, fail=True))
        tip = self.git(work, "rev-parse", "HEAD").decode().strip()
        self.assertTrue(json.loads(self.cli("audit"))["external_anchor"])
        anchor.write_text("bad")
        self.cli("finish", key, "--approve", tip, fail=True)
        self.cli("watch", "--count", "1", fail=True)
        anchor.unlink()
        self.cli("audit", fail=True)
        cfg.write_text('{"require_check": false, "require_check": true}')
        self.cli("start", fail=True)
        self.cli("start", "--require-check", "--launch", fail=True)
        self.cli("resume", key, fail=True)
        cfg.write_text('{"protected_dirs": ["../unsafe"]}')
        self.cli("start", fail=True)
        cfg.write_text('{"require_check": true}')
        self.cli("finish", key, "--approve", tip, fail=True)

    def test_measurement_requires_independent_evidence(self):
        import hashlib
        key, _ = self.start()
        self.env["AGENT_CONTROL_SESSION"] = key
        self.cli("hook", data=json.dumps(dict(hook_event_name="PreToolUse", call_id="example")))
        self.cli("guard", data=json.dumps(dict(hook_event_name="PreToolUse", tool_name="Write",
                                              call_id="blocked")), fail=True)
        report = json.loads(self.cli("measure"))
        self.assertIsNone(report["missing_fraction"])
        self.assertIsNone(report["false_fraction_of_reviewed"])
        self.assertEqual(report["pending"], 1)
        expected = self.base / "expected.json"
        expected.write_text(json.dumps([key + ":" + hashlib.sha256(v.encode()).hexdigest()[:24]
                                        for v in ("example", "missing")]))
        reviews = self.base / "labels.json"
        reviews.write_text(json.dumps({next(iter(report["flags"])): "false_positive"}))
        result = json.loads(self.cli("measure", "--expected", expected, "--reviews", reviews))
        self.assertEqual((result["missing_fraction"], result["false_fraction_of_reviewed"]), (0.5, 1))
        reviews.write_text('{"stale":"confirmed"}')
        self.cli("measure", "--reviews", reviews, fail=True)

    def test_heartbeat_detects_stale_and_stopped_monitor(self):
        self.start()
        self.cli("heartbeat", fail=True)
        with subprocess.Popen([sys.executable, CLI, "watch", "--interval", "60"], cwd=self.repo,
                              env=self.env, stdout=subprocess.PIPE, text=True) as proc:
            try:
                pulse = self.state / "watch.json"
                for _ in range(150):
                    if pulse.exists() and "sample" in pulse.read_text():
                        break
                    time.sleep(0.05)
                self.assertEqual(json.loads(self.cli("heartbeat"))["status"], "healthy")
                self.cli("watch", "--count", "1", fail=True)
                data = json.loads(pulse.read_text())
                pulse.write_text(json.dumps(dict(data, ts=float("nan"))))
                self.cli("heartbeat", fail=True)
                data["ts"] -= 240
                pulse.write_text(json.dumps(data))
                self.cli("heartbeat", fail=True)
                data["ts"] += 240
                pulse.write_text(json.dumps(data))
            finally:
                proc.terminate()
                proc.wait(timeout=5)
        self.cli("heartbeat", fail=True)

    def test_risk_observation_and_outcomes(self):
        key, work = self.start()
        (work / "service.py").write_text("pass")
        self.commit(work, "service.py")
        report = json.loads(self.cli("risk", key))
        self.assertEqual((report["mode"], report["risk"]), ("observe", "medium"))
        self.assertIn("Last assessment", Path(self.cli("dashboard").strip()).read_text())
        self.cli("finish", key)
        self.cli("outcome", key, "--incident", "yes", "--reverted", "yes")
        self.cli("outcome", key, "--incident", "no", "--reverted", "yes")
        metrics = json.loads(self.cli("measure"))
        self.assertEqual(metrics["outcomes"], 1)
        self.assertEqual(metrics["outcome_fractions"], {"incident": 0, "reverted": 1})
        self.assertEqual(metrics["risk_counts"]["medium"], 1)
        self.assertIsNone(metrics["median_recovery_seconds"])
        self.assertIsNone(metrics["risk_evaluation"]["accuracy"])
        labels = self.base / "risk.json"
        labels.write_text(json.dumps({next(iter(metrics["assessments"])): "high"}))
        evaluated = json.loads(self.cli("measure", "--risk-labels", labels))["risk_evaluation"]
        self.assertEqual((evaluated["under"], evaluated["accuracy"]), (1, 0))

    def test_blind_queue_deduplicates_and_hides_prediction(self):
        key, work = self.start()
        self.assertIsNone(json.loads(self.cli("measure"))["risk_evaluation"]["coverage"])
        for text in ("one", "two"):
            (work / "logic").write_text(text)
            self.commit(work, "logic")
            self.cli("risk", key)
            self.cli("risk", key)
        queue = json.loads(self.cli("measure", "--blind"))
        self.assertEqual(len(queue), 2)
        self.assertTrue(all(set(task) == {"base", "tip", "session"} for task in queue.values()))
        self.assertEqual(len({task["tip"] for task in queue.values()}), 2)
        report = json.loads(self.cli("measure"))
        labels = self.base / "review.json"
        labels.write_text(json.dumps({event: "high" for event in list(report["assessments"])[:2]}))
        self.cli("measure", "--risk-labels", labels, fail=True)
        later = next(key for key in report["assessments"] if key not in queue)
        labels.write_text(json.dumps({later: "high"}))
        self.cli("measure", "--risk-labels", labels, fail=True)
        labels.write_text(json.dumps({next(iter(queue)): "high"}))
        summary = json.loads(self.cli("measure", "--risk-labels", labels))["risk_evaluation"]
        self.assertEqual((summary["samples"], summary["pending"], summary["coverage"]), (2, 1, 0.5))

    def test_protected_files_match_exactly(self):
        key, work = self.start()
        cfg = self.state / "policy.json"
        cfg.write_text('{"protected_files":["../bad"]}')
        self.cli("risk", key, fail=True)
        cfg.write_text('{"protected_files":["CONTROL"]}')
        (work / "control.md").write_text("description")
        self.commit(work, "control.md")
        self.assertEqual(json.loads(self.cli("risk", key))["risk"], "low")
        (work / "control").write_text("logic")
        self.commit(work, "control")
        decision = json.loads(self.cli("risk", key))
        self.assertEqual(decision["risk"], "high")
        self.assertIn("protected_path", decision["reasons"])
        self.cli("finish", key, fail=True)
        self.cli("finish", key, "--approve", decision["tip"])

    def test_build_files_require_review(self):
        key, work = self.start()
        (self.state / "policy.json").write_text('{"risk_mode":"enforce"}')
        for name in ("requirements.txt", "CMakeLists.txt"):
            (work / name).write_text("example")
            self.commit(work, name)
        self.assertEqual(json.loads(self.cli("risk", key))["risk"], "medium")
        self.cli("verify", key, sys.executable, "-c", "pass")
        self.assertIn("Independent review", self.cli("finish", key, fail=True))

    def test_baseline_rejects_invalid_quality_evidence(self):
        import hashlib
        key, work = self.start()
        (self.state / "audit.sha256").unlink()
        tip = self.git(work, "rev-parse", "HEAD").decode().strip()
        for extra in (dict(event="outcome", incident=2, reverted=False),
                      dict(event="risk_assessed", risk="other", mode="observe"),
                      dict(event="risk_assessed", risk="low", mode="off")):
            raw = (json.dumps(dict(session=key, tip=tip, ts=1, **extra)) + "\n").encode()
            (self.state / "audit.jsonl").write_bytes(raw)
            self.cli("baseline", "--trust-sha256", hashlib.sha256(raw).hexdigest(), fail=True)

    def test_enforced_documentation_check(self):
        key, work = self.start()
        (self.state / "policy.json").write_text('{"risk_mode":"enforce"}')
        (work / "README.md").write_text("docs")
        self.commit(work, "README.md")
        self.assertEqual(json.loads(self.cli("risk", key))["risk"], "low")
        self.cli("finish", key, fail=True)
        self.cli("verify", key, sys.executable, "-c", "pass")
        self.cli("finish", key)

    def test_enforced_review_is_bound_to_role_and_commit(self):
        key, work = self.start()
        keys = {}
        for role in ("submitter", "reviewer"):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(self.base / role)],
                           env=self.env, check=True)
            keys[role] = " ".join((self.base / (role + ".pub")).read_text().split()[:2])
        policy = self.state / "policy.json"
        policy.write_text(json.dumps(dict(risk_mode="enforce", review_keys=dict(keys, reviewer=keys["submitter"]))))
        self.cli("risk", key, fail=True)
        policy.write_text(json.dumps(dict(risk_mode="enforce", review_keys=keys)))
        (work / "billing.py").write_text("pass")
        self.commit(work, "billing.py")
        def sign():
            data = self.cli("risk", key)
            self.assertEqual(json.loads(data)["risk"], "high")
            for role in keys:
                signed = subprocess.check_output(["ssh-keygen", "-Y", "sign", "-f", str(self.base / role),
                                                  "-n", "agent-control-" + role], input=data.encode(), env=self.env)
                (self.base / (role + ".sig")).write_bytes(signed)
            return json.loads(data)["tip"]
        tip = sign()
        self.cli("verify", key, sys.executable, "-c", "pass")
        sigs = ["--submitter-sig", self.base / "submitter.sig", "--reviewer-sig", self.base / "reviewer.sig"]
        self.cli("finish", key, "--approve", tip, fail=True)
        self.cli("finish", key, "--approve", tip, *sigs[:-1], sigs[1], fail=True)
        self.cli("finish", key, *sigs, fail=True)
        (work / "billing.py").write_text("pass\n")
        self.commit(work, "billing.py")
        self.cli("verify", key, sys.executable, "-c", "pass")
        new = self.git(work, "rev-parse", "HEAD").decode().strip()
        self.cli("finish", key, "--approve", new, *sigs, fail=True)
        self.assertEqual(sign(), new)
        self.cli("finish", key, "--approve", new, *sigs)

    def test_github_advisory_is_read_only(self):
        key, work = self.start()
        tip = self.git(work, "rev-parse", "HEAD").decode().strip()
        stub = self.bin / "gh"
        stub.write_text("""#!/bin/sh
test "$1" = api && test "$6" = "repos/sample/app/commits/TIP/check-runs?per_page=100" || exit 3
echo '[{"check_runs":[{"name":"Claude Approvals","status":"completed","head_sha":"TIP","conclusion":"success","output":{"title":"(observe mode) Waiting"}}]}]'
""".replace("TIP", tip))
        stub.chmod(0o755)
        result = json.loads(self.cli("github", key, "--repo", "sample/app"))
        self.assertTrue(result["advisory_only"])
        self.assertIn("observe mode", result["checks"][0]["title"])
        self.cli("github", key, "--repo", "sample/../app", fail=True)

    def test_advisory_content_does_not_change_handoff_or_log_code(self):
        key, work = self.start()
        file = work / "logic.py"
        file.write_text("verifyToken(private_marker)\ncharge(customer)\nuser.role = 'owner'\n")
        self.commit(work, file.name)
        file.write_text("total = 100\n")
        self.commit(work, file.name)
        summary = json.loads(self.cli("risk", key, "--explain"))
        self.assertEqual((summary["risk"], summary["candidate"]), ("medium", "high"))
        self.assertEqual(summary["signals"], ["authentication", "authorization", "billing"])
        self.assertNotIn("signals", json.loads(self.cli("risk", key)))
        self.cli("finish", key)
        self.assertNotIn("private_marker", (self.state / "audit.jsonl").read_text())
        self.assertIn("Advisory · high", Path(self.cli("dashboard").strip()).read_text())

    def test_invalid_scan_metadata_is_rejected(self):
        import hashlib
        key, work = self.start()
        (self.state / "audit.sha256").unlink()
        tip = self.git(work, "rev-parse", "HEAD").decode().strip()
        for fields in (dict(candidate="high"), dict(scan="partial", signals=[]),
                       dict(scan="complete", signals=[], candidate=None)):
            raw = (json.dumps(dict(event="risk_assessed", session=key, tip=tip, ts=1,
                                   mode="observe", risk="medium", **fields)) + "\n").encode()
            (self.state / "audit.jsonl").write_bytes(raw)
            self.cli("baseline", "--trust-sha256", hashlib.sha256(raw).hexdigest(), fail=True)

    def test_sensitive_output_in_neutral_file(self):
        key, work = self.start()
        for code in ("notify(all_members, customer_email)", "log.info(request.headers.cookie)"):
            (work / "worker.py").write_text(code)
            self.commit(work, "worker.py")
            result = json.loads(self.cli("risk", key, "--explain"))
            self.assertEqual(result["candidate"], "critical" if code.startswith("log.") else "high")
            self.assertIn("sensitive_output", result["signals"])

    def test_export_declaration_is_not_output(self):
        key, work = self.start()
        (work / "ui.ts").write_text("export function style(binding: TokenBinding) { return binding }")
        self.commit(work, "ui.ts")
        result = json.loads(self.cli("risk", key, "--explain"))
        self.assertNotIn("sensitive_output", result["signals"])

    def test_template_change_with_unchanged_logger(self):
        (self.repo / "worker.ts").write_text("console.log(`user\nname`);")
        self.commit(self.repo, "worker.ts")
        key, work = self.start()
        (work / "worker.ts").write_text("console.log(`user\n${password}`);")
        self.commit(work, "worker.ts")
        result = json.loads(self.cli("risk", key, "--explain"))
        self.assertIn("credential_to_log", result["signals"])

    def test_script_flows(self):
        for filename, code, signal in (
            ("worker.ts", "const value: string = req.cookies.get('session');\nlogger.debug(\n value);", "credential_to_log"),
            ("worker.js", "const v = req.headers.cookie; const alias = v; console.log(alias)", "credential_to_log"),
            ("worker.cts", "const v = req.headers.cookie; console.log(`value=${v}`)", "credential_to_log"),
            ("worker.tsx", "const dest = org.allMembers; sendInvoice(dest, invoice)", "broad_delivery"),
            ("worker.mjs", "let v = req.headers.cookie; v = 0; console.log(v); // log.info(password)", None),
            ("worker.jsx", "if (password) console.log('cookie'); /* log.info(password) */", None),
        ):
            key, work = self.start()
            (work / filename).write_text(code)
            self.commit(work, filename)
            result = json.loads(self.cli("risk", key, "--explain"))
            self.assertEqual(result["scan"], "complete")
            if signal:
                self.assertIn(signal, result["signals"])
            else:
                self.assertNotIn("credential_to_log", result["signals"])

    def test_python_flows_and_deferred_labels(self):
        for code, signal in (
            ("def emit(x): log.debug(f'{x}')\nv = request.cookies.get('session')\nemit(v)", "credential_to_log"),
            ("dest = org.all_members\nsend_invoice(dest, invoice)", "broad_delivery"),
            ("v = request.cookies['session']\nv = 0\nlog.debug(v)", None),
        ):
            key, work = self.start()
            (work / "worker.py").write_text(code)
            self.commit(work, "worker.py")
            result = json.loads(self.cli("risk", key, "--explain"))
            if signal:
                self.assertIn(signal, result["signals"])
            else:
                self.assertNotIn("credential_to_log", result["signals"])
        keys = list(json.loads(self.cli("measure", "--blind")))
        labels = self.base / "human.json"
        labels.write_text(json.dumps(dict.fromkeys(keys, "deferred")))
        report = json.loads(self.cli("measure", "--risk-labels", labels))["risk_evaluation"]
        self.assertEqual((report["pending"], report["deferred"], report["labeled"]), (0, 3, 0))
        self.assertIsNone(report["accuracy"])

    def test_invalid_python_is_partial(self):
        key, work = self.start()
        (work / "worker.py").write_text("def broken(")
        self.commit(work, "worker.py")
        result = json.loads(self.cli("risk", key, "--explain"))
        self.assertEqual(result["scan"], "partial")
        self.assertIsNone(result["candidate"])

    def test_partial_patch_is_not_scored(self):
        key, work = self.start()
        (work / "asset").write_bytes(b"data\0")
        self.commit(work, "asset")
        item = json.loads(self.cli("risk", key, "--explain"))
        self.assertEqual(item["scan"], "partial")
        self.assertIsNone(item["candidate"])
        metrics = json.loads(self.cli("measure"))
        self.assertEqual(metrics["risk_evaluation"]["complete"], 0)

    def test_advisory_review_matrix(self):
        cases = (
            ("ts", 'const dialog = page.getByRole("dialog");', "medium"),
            ("js", """screen.queryByRole('button', {name: 'Save'})""", "medium"),
            ("tsx", """expect(selector).toBe('[role="listitem"]')""", "medium"),
            ("jsx", '<span role="img">Example</span>', "medium"),
            ("ts", 'page.getByRole("dialog"); user.role = "owner";', "high"),
            ("ts", 'if (count < 2) user.role = "owner";', "high"),
            ("js", 'getByRole("admin")', "high"),
            ("js", 'const [role = "button"] = values;', "high"),
            ("js", 'console.log(response.bearerToken)', "critical"),
            ("ts", 'if (!authorize(user)) return;', "high"),
            ("js", 'charge(customer, total)', "high"),
            ("py", 'send_invoice(org.all_members, invoice)', "high"),
            ("js", 'unlinkSync(path)', "high"),
            ("ts", 'const v = response.refreshToken; console.warn(v)', "critical"),
            ("py", 'value = row["id_token"]\nlogger.info(value)', "critical"),
            ("js", 'const key = request.headers.authorization; console.log(key)', "critical"),
            ("py", 'v = request.cookies["session"]\nlogger.debug(v)', "critical"),
        )
        for suffix, source, expected in cases:
            with self.subTest(source=source):
                key, work = self.start()
                filename = "worker." + suffix
                (work / filename).write_text(source)
                self.commit(work, filename)
                review = json.loads(self.cli("risk", key, "--explain"))
                self.assertEqual(review["risk"], "medium")
                self.assertEqual(review["candidate"], expected)

    def test_paired_evaluation_and_ui_roles(self):
        key, work = self.start()
        labels = self.base / "labels.json"
        ai = self.base / "ai.json"
        for line in ('<span role="img">Example</span>', 'protected_files = ["deploy"]'):
            (work / "sample").write_text(line)
            self.commit(work, "sample")
            self.cli("risk", key)
        first, second = json.loads(self.cli("measure", "--blind"))
        ai.write_text(json.dumps({second: "medium"}))
        report = json.loads(self.cli("measure", "--ai-labels", ai))
        self.assertIsNone(report["risk_evaluation"]["comparison"]["ai"]["accuracy"])
        self.assertEqual(report["assessments"][first]["signals"], [])
        labels.write_text(json.dumps({first: "medium", second: "high"}))
        options = ("--risk-labels", labels, "--ai-labels", ai)
        result = json.loads(self.cli("measure", *options))["risk_evaluation"]
        self.assertEqual(result["accuracy"], 0.5)
        self.assertEqual(result["comparison"]["candidate"]["accuracy"], 1.0)
        self.assertEqual(result["comparison"]["risk"]["under"], 1)
        self.assertEqual(result["comparison"]["ai"]["under"], 1)
        self.assertEqual(result["comparison"]["risk"]["labeled"], 1)
        page = Path(self.cli("dashboard", *options).strip()).read_text()
        self.assertIn("100% of 1", page)
        self.assertIn("AI review accuracy", page)
        ai.write_text('{"unknown":"medium"}')
        self.cli("dashboard", *options, fail=True)

    def test_path_validation(self):
        self.cli("status", "../outside", fail=True)
        self.env["AGENT_CONTROL_HOME"] = str(self.repo / "nested")
        self.cli("start", fail=True)

    def test_duplicate_launch_and_crash(self):
        key, work = self.start()
        (self.bin / "codex").write_text("#!/bin/sh\necho safe > progress\nexec sleep 15\n")
        proc = subprocess.Popen([sys.executable, CLI, "resume", key], cwd=self.repo, env=self.env,
                                start_new_session=True)
        try:
            for _ in range(100):
                if (work / "progress").exists():
                    break
                time.sleep(.05)
            self.assertTrue((work / "progress").exists())
            self.cli("resume", key, "--client", "claude", fail=True)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, 9)
            proc.wait(timeout=5)
        self.assertEqual(json.loads(self.cli("status", key))["phase"], "interrupted")
        self.cli("resume", key, "--client", "claude")
        self.assertEqual((work / "progress").read_text().strip(), "safe")

    def test_install_retains_data(self):
        key, work = self.start()
        target = self.base / "tools"
        for action in ("install","update","uninstall"):
            subprocess.run([sys.executable, ROOT/"install.py", action, "--bin", target],
                           env=self.env, check=True, capture_output=True)
            if action != "uninstall":
                subprocess.run([target/"agent-control", "status", key], env=self.env,
                               capture_output=True, check=True)
        self.assertFalse((target / "agent-control").exists())
        self.assertTrue(work.is_dir())

    def test_failed_setup_does_not_block_peer(self):
        key, work = self.start()
        (work / "ok").write_text("safe")
        self.commit(work, "ok")
        failed = self.state / "abc123abc123"
        failed.mkdir()
        state = json.loads((self.state / key / "state.json").read_text())
        state["phase"] = "setup_failed"
        (failed / "state.json").write_text(json.dumps(state))
        self.assertIn("agent-control/", self.cli("finish", key))

    def test_install_refuses_foreign_executable(self):
        original = self.bin / "agent-control"
        original.write_text("untouched")
        for action in ("install", "update", "uninstall"):
            proc = subprocess.run([sys.executable, ROOT/"install.py", action, "--bin", self.bin],
                                  env=self.env, capture_output=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(original.read_text(), "untouched")

    def test_hidden_index_edits_block_cleanup(self):
        for flag in ("--assume-unchanged", "--skip-worktree"):
            key, work = self.start()
            self.cli("finish", key)
            self.git(work, "update-index", flag, ".gitignore")
            (work / ".gitignore").write_text("important")
            self.assertIn("Index flags", self.cli("cleanup", key, fail=True))
            self.assertEqual((work / ".gitignore").read_text(), "important")

    def test_descendant_is_not_an_output_branch(self):
        key, work = self.start()
        (work / "file").write_text("keep")
        self.commit(work, "file")
        self.git(work, "branch", "agent-control/" + key + "/other")
        self.cli("finish", key, fail=True)
        self.assertEqual(json.loads(self.cli("status", key))["phase"], "ready")

    def test_modified_install_is_retained(self):
        command = [sys.executable, ROOT/"install.py"]
        subprocess.run(command + ["install", "--bin", self.bin], env=self.env, check=True, capture_output=True)
        path = self.bin / "agent-control"
        changed = path.read_bytes() + b"# Local modification\n"
        path.write_bytes(changed)
        for action in ("update", "uninstall"):
            result = subprocess.run(command + [action, "--bin", self.bin], env=self.env, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(path.read_bytes(), changed)

    def test_config_isolation(self):
        config = self.base / ".gitconfig"
        config.write_text("invalid [ config")
        self.start()

    def test_hook_refuses_oversized_input_and_redirected_log(self):
        key, _ = self.start()
        self.env["AGENT_CONTROL_SESSION"] = key
        data = json.dumps(dict(hook_event_name="PreToolUse"))
        self.cli("hook", data=data.ljust(1048577), fail=True)
        path = self.state / "audit.jsonl"
        path.rename(self.state / "original-log")
        path.symlink_to(self.repo / "original")
        self.cli("hook", data=data, fail=True)
        self.assertEqual((self.repo / "original").read_text(), "keep")
