<img src="assets/mark.svg" width="64" height="64" alt="Modelina">

# Agent Control

**A safety layer for AI agents**

What happens when a coding agent makes a mistake? Agent Control helps you check the change, limit its impact, trace what happened and restart from a known commit.

The local CLI works with Codex and Claude Code. You can use it with a single agent or several. Git worktrees keep edits separate and a human decides what to merge.

**Preview · 0.10.0** · macOS · Python 3.11+ · Git 2.31+ · standard library only

This independent CLI shares a name with [agentcontrol/agent-control](https://github.com/agentcontrol/agent-control). This preview uses the local installer below and has no published package.

## Try it in a minute

From this directory, run `python3 demo.py`. A simulated change produces a total of 105 when the expected result is 100. The demo runs a failing check, quarantines the session and restores the original base in a fresh worktree. It checks that the source checkout and the failed work are both preserved. Pass a new filename, for example `python3 demo.py preview.html`, to keep a dashboard snapshot. No agent login or model calls are involved.

Run `python3 -m unittest discover -s tests -v` for the integration tests. They use local stand-ins for both clients. The test suite has been exercised on macOS with Python 3.13 and 3.15.

## Start a session

Use the full path to this checkout's executable or the installed copy. The following example uses the installed copy.

```sh
python3 install.py install
AC="$HOME/.local/share/agent-control/bin/agent-control"
"$AC" start --repo /path/to/project --client codex --launch
"$AC" list
"$AC" dashboard
```

Start from a trusted Git repository with at least one commit. The new worktree begins at HEAD. Existing uncommitted edits, ignored files and local dependencies stay in the original checkout. Omit `--launch` to prepare a worktree without starting a client. The command prints a JSON object containing the ID and worktree path before launch.

The launcher uses `codex` or `claude` on PATH and the client's existing login. It passes no approval overrides or initial prompt. Client calls may consume your plan or incur costs. Agent Control does not install client software, edit shell startup files, configure hooks or start background services.

## What the controls cover

| Goal | Local controls | Limit |
| --- | --- | --- |
| Detect | Git checks, an operator-selected project test, path overlap and hook pairing | A passing test only covers its assertions. Both halves of a hook pair can disappear. |
| Contain | Detached worktree, per-session quarantine, store-wide pause and optional commit approval | Clients still have the permissions of your account. |
| Trace | Session transitions, verification outcomes, recovery links, local checksum and seven daily buckets | The same account can rewrite the log and checksum. |
| Recover | A fresh session at the original base commit while retaining the held worktree | External changes, credentials, uncommitted files and databases are outside Git recovery. |

Run a one-time check or start a foreground monitor. You control where to store trusted audit anchors. Agent Control does not register system services, upload logs or configure client permissions.

## Verify before handing off a change

For work that requires a check, add `--require-check` when creating the session. After the client exits, inspect the worktree and commit the intended changes there. Choose a trusted check independently of the agent. For a Python project with a unittest suite, run the following commands, replacing ID and REVIEWED_COMMIT with the actual values.

```sh
"$AC" start --repo /path/to/project --client codex --require-check --launch
"$AC" verify ID -- python3 -m unittest discover -s tests
"$AC" doctor
"$AC" dashboard
# Inspect the full diff, test coverage and the commit printed by verify before approval.
"$AC" finish ID --approve REVIEWED_COMMIT
```

`verify ID` alone runs Git checks. With a command it runs that program directly in the worktree with a ten-minute timeout. A check can execute repository code. Its exit status, clean Git state and unchanged HEAD determine whether the commit qualifies. A new verification attempt clears the previous result. For a required check, finish needs a passing command and explicit approval of that exact commit. An approval is an operator action, with no separate identity enforcement. Ordinary sessions keep the Git-only finish workflow.

## Respond to a failed check

1. Run `"$AC" quarantine ID` to block new launches, checks, finish and cleanup for that session. Stop any active client yourself. Use `pause` for a wider incident.
2. Inspect `status ID`, `doctor` and the worktree. Preserve evidence before changing anything. Recovery requires an unpaused store and an idle, held session.
3. Run `"$AC" recover ID`. A new ID starts at the saved base commit with the same dependencies and check requirement. The original stays held. Only this direct recovery session ignores path overlap with its held parent. Other overlaps still block finish.
4. Reapply only reviewed changes. Verify the new session and inspect the resulting branch. Use `release ID` only if the original should be usable again.

## Check the audit trail

Run `doctor` for the checksum, recent events, local-day counts for the past seven days, holds and unmatched tool events. The command exits nonzero for audit errors, missing session history, incomplete hook pairs or interrupted work. Pending calls may still be running. Use `doctor --expect-hooks` if hooks are configured. It also flags a store without tool events and launches without any subsequent tool event. A successful report cannot establish complete coverage or assess the quality of the code. Check the dashboard for project check failures and shared paths.

## Monitor the audit log separately

Start with a trusted store containing at least one event. Run `"$AC" audit` and review the JSON. Save its `anchor` value (byte length and SHA-256) through a separate trusted channel. Keep a copy that the client account cannot change. Use that previously saved value as `ANCHOR` below. Generating a new value from a suspect log defeats this comparison.

```sh
"$AC" audit --anchor "$ANCHOR"
"$AC" doctor --anchor "$ANCHOR" --expect-hooks
"$AC" dashboard --anchor "$ANCHOR"
"$AC" watch --anchor "$ANCHOR" --interval 60 --timeout 30 --count 3
```

- `audit` checks the history without opening worktrees or running Git. It verifies the saved prefix while allowing new events. Missing history, truncated data, a changed prefix, or an invalid anchor produces a nonzero exit. Use `finish ID --anchor "$ANCHOR"` to require this check before creating a branch. An anchor covers only the bytes it identifies.
- `watch` runs a separate audit process per sample and writes one JSON line to stdout, including issues and the last accepted anchor. Watch keeps that anchor in memory across probes. A failed probe leaves it in place. Without an initial anchor, trust begins at the first valid log. Preserve a reviewed anchor separately across restarts.
- Omit `--count` for continuous foreground monitoring until Ctrl-C. Bounded runs exit nonzero if any sample reports issues. Set `--expect-hooks` only when hooks should be present. A pending call may be in progress. A quiet monitor is not proof of success. Check for missing samples from an independent supervisor.
- Only `doctor` adds session and worktree diagnostics. The dashboard reports a static result. Inspect the integrity field even if HTML generation succeeds.

## Configure a local policy

The optional `policy.json` lives directly in the private Agent Control state directory. Keep it outside project checkouts. It is a local configuration file and cannot authenticate an approver. Start with the keys you need. This example assumes you have already saved a trusted anchor.

```json
{
  "protected_files": ["bin/release", "src/access.py"],
  "protected_dirs": ["src/customer-data", "infra"],
  "deny_tools": ["ExampleTool"],
  "require_check": true,
  "anchor_file": "/Volumes/Trusted/agent-control.anchor"
}
```

- `protected_files` adds exact repository-relative paths. Use it for sensitive logic in otherwise ordinary files. Matching ignores case and normalizes Unicode. No wildcard expansion occurs.
- `protected_dirs` adds root-relative directory names to the built-in handoff rules. Omit leading and trailing slashes. `deny_tools` adds exact names to the optional guard. Neither list removes existing protections.
- `require_check` applies to handoff and is retained by newly created sessions even after the policy changes. Project checks and explicit commit approval remain separate steps.
- `anchor_file` points to an existing, account-owned regular file outside the store containing one trusted anchor. No links or multiple hard links. Mount a protected copy read-only. Audit, doctor, dashboard, measure, watch probes and finish check the file automatically. A supplied `--anchor` is checked in addition. Missing or mismatched evidence prevents handoff. The CLI never uploads or rotates this file. Omit the key if you have no trusted anchor yet.
- Keep an independent copy of the policy. A missing policy selects the built-in defaults. Anyone controlling this account can remove the file.

## Check whether monitoring is alive

Start `"$AC" watch --interval 60` in a separate terminal. From an independent process using the same store run `"$AC" heartbeat --max-age 180`. Only a held monitor lock and a recent successful sample return zero. Stopped, stale, unreadable or alerting monitors return nonzero. Choose a threshold longer than the interval plus the probe timeout and scheduling delay. The dashboard uses 180 seconds. Only one monitor can run per store. A bounded watch reports stopped after exiting, even if its last sample passed. No scheduler is installed.

## Measure coverage and review decisions

Run `"$AC" measure` to list local denials and protected-path blocks. To assess recording coverage, supply an independent inventory of expected client calls. Do not derive this inventory from the audit log being evaluated.

```sh
"$AC" measure --expected expected.json --reviews reviews.json
```

Both inputs are optional account-owned files. The output covers the current log. Use stable session IDs and unique call IDs within each session.

- `expected.json` is a JSON array of unique strings such as `["0123456789ab:0123456789abcdef01234567"]`. Each value combines a session ID with the first 24 lowercase hex characters of SHA-256 over the UTF-8 call ID. A matching pre-tool event or explicit tool denial counts as recorded. A missing post event is assessed separately by `audit`. The missing fraction is missing expected calls divided by supplied calls.
- `reviews.json` maps the exact keys under `flags` to `"confirmed"` or `"false_positive"`. Each key binds a line number and the digest of that event. Unknown keys are rejected. The false fraction counts false alerts among reviewed alerts only. Pending decisions are shown separately. This cannot estimate the proportion of all safe actions that would trigger an alert.
- A missing denominator yields JSON `null`. The tool never approves changes or relaxes controls based on these figures.

## Observe risk before enforcing review

Run `"$AC" risk ID` on a clean, committed worktree to see the session, base, tip, policy digest, risk and proposed requirements. The dashboard shows the last assessment with its commit. Reassess after changes. Finish always recomputes the decision. The default `risk_mode` is `observe`. Existing holds, required checks, approvals for protected paths and blocks for potential secret paths remain active.

The classifier uses file paths across the commit range, including intermediate changes. The highest matched level wins. It cannot understand the purpose or consequences of code. The table describes the additional rules when the local policy sets `"risk_mode": "enforce"`.

| Level | Typical match | Required for handoff in enforce mode |
| --- | --- | --- |
| Low | Only Markdown or reStructuredText outside sensitive paths, or no changes | Passing project command on this commit |
| Medium | Other changes, including tests, dependencies and build files | Passing project command and separate submitter and reviewer signatures |
| High | Protected paths, GitHub or Claude configuration, CODEOWNERS, or sensitive terms such as auth, billing and security | Medium requirements plus explicit approval of the tip |
| Critical | Potential secret paths listed below | Blocked even with signatures and approval |

An existing `require_check` policy or session flag also requires explicit approval at low and medium levels. Critical changes have no override. Avoid using these heuristics alone to decide which changes can reach production.

### Review with separate keys

Use OpenSSH with `ssh-keygen -Y` for signing and verification. In the local policy, add `review_keys` with two properties named `submitter` and `reviewer`. Each value must be a different Ed25519 public key in `ssh-ed25519 BASE64` format without the trailing comment. Keep private keys outside the store and under separate custody. Without both public keys and both valid signatures, medium and high handoffs in enforce mode are refused.

1. Set the policy before assessment. Run the project check and save the exact output of `"$AC" risk ID > assessment.json` **outside** the worktree. Inspect the diff and review all commits from the base through the tip. Have each signer independently verify the manifest, repository and policy against trusted evidence.
2. The submitter signs on their own machine with `ssh-keygen -Y sign -f /path/to/submitter-key -n agent-control-submitter < assessment.json > submitter.sig`.
3. The reviewer signs the same bytes independently with `ssh-keygen -Y sign -f /path/to/reviewer-key -n agent-control-reviewer < assessment.json > reviewer.sig`.
4. Return the two detached signatures to the operator. Use `"$AC" finish ID --submitter-sig submitter.sig --reviewer-sig reviewer.sig --approve FULL_COMMIT_ID`. Change the tip or effective policy and the original signatures no longer match.

Signatures attest to the manifest, not the test output. The operator controls the store and can bypass this local workflow. Use remote protections for accountable review.

### Inspect advisory changes

Run `"$AC" risk ID --explain` for a path decision, the candidate level, scan status and matched categories. Continue signing the output of plain `risk ID`. The extended JSON is for inspection only. Neither advisory signals nor AI labels can approve, block or downgrade a change. Finish computes and records both results. The path rules above still determine the handoff requirements.

The candidate starts at the path level. A matched operation raises low or medium to high. The local scanner examines added and removed lines across the commit range, including intermediate commits. Patterns cover authentication, billing, permissions, approval policy, destructive operations and possible sensitive output. A removed check can be just as important as a new one. Rule matches are hints for a reviewer. Comments, string literals, test code and naming conventions can mislead the scanner.

The scanner skips binary content and lines over 16 KiB, marking the assessment partial. A patch over 4 MiB, a Git error or a 15-second read timeout produces an unavailable result. Partial and unavailable scans have no candidate score. Only categories, status and decisions enter the audit record. No source is sent to a model. Even a complete scan cannot establish data flow or detect every sensitive operation.

### Evaluate classification and outcomes

Start in observe mode. Export the review queue outside the repository with `"$AC" measure --blind > queue.json`. Only share this file with trusted reviewers. It contains opaque event keys, session IDs, starting commits and proposed tips. Older events may have a null base. Supply the repository and missing base separately. The export omits predictions and keeps the first assessment of each session and commit. Reviewers should inspect the full history independently before seeing the model or rule output.

For Python, the advisory scan also follows simple assignments and one level of same-file helper calls. A credential reaching a logger suggests Critical. Sending an invoice to a broad group suggests at least High. It checks changed statements against the committed file, including unchanged sources. It can miss branches, indirect calls and cross-file flows. A complete scan means the checks ran, with no guarantee of safety.

For JavaScript and TypeScript (including JSX, TSX and module variants), the scanner tracks simple local aliases, typed declarations and direct template substitutions in calls such as `console.log(value)` and `sendInvoice(group, invoice)`. This token-based check can misread regular expressions, JSX, nested scopes or sanitizers. It can miss destructuring, multiple calls in a statement and indirect flows. No Node runtime is required.

Credential names include refresh tokens, ID tokens and bearer tokens. Common accessibility roles in markup, selectors and queries such as `getByRole("dialog")` are excluded from the authorization heuristic. A role assignment elsewhere on the line still counts. Deletion calls in test files remain visible because the scanner cannot establish that their targets are disposable.

Create a JSON object mapping each reviewed event key to `low`, `medium`, `high` or `critical`. Use `deferred` for a human decision on hold. Deferred cases are counted separately and excluded from scores and pending counts. Leave unreviewed keys out. Run `"$AC" measure --risk-labels labels.json` for coverage, pending count, underestimates, overestimates and accuracy. Only the first assessment key for each session and tip is accepted, even if the policy changed later. When upgrading, match older labels to the exported queue and review any changed context before reusing a label. Risk counts use the latest assessment per session. Multiple commits from one task can still be correlated. For enforcement decisions, select representative independent changes across levels and record who evaluated them. Keep historical replays and model judgments separate from live human reviews.

For an independent AI comparison, have a separate reviewer assess the same commits without seeing predictions. Supply AI decisions in a second file using the same queue keys. The CLI reads these files locally. It does not call a model or transmit your changes.

```sh
"$AC" measure --risk-labels human.json --ai-labels ai.json
"$AC" dashboard --risk-labels human.json --ai-labels ai.json
```

The comparison uses only complete scans with human labels and, when requested, AI labels for the same keys. It reports accuracy and counts of underestimates and overestimates for each method. The original top-level accuracy uses all human-labeled path decisions. Older assessments without scan metadata are excluded from the paired comparison. With only `--ai-labels`, the dashboard shows agreement counts without reporting human accuracy. Missing evidence is never counted as a correct prediction.

After the observation period for a finished branch, record outcomes explicitly, for example `"$AC" outcome ID --incident no --reverted yes`. A later entry corrects the previous one for that session. Use a consistent window and avoid counting unmerged branches as successful deployments. Measure reports incident and revert fractions over labeled sessions and the median seconds from quarantine to the first recovery before release. Recovery here means rebuilding a worktree, not restoring a production service. No outcome is inferred from missing data. Compare successive reports before changing enforcement. No thresholds or approval rules change automatically.

## Local checks and pull request review

Run `"$AC" github ID --repo OWNER/REPO` to read GitHub.com check runs for the exact worktree or finished commit via an authenticated GitHub CLI with pagination support. This sends the repository name and commit ID to GitHub. It reports check titles, including Claude Approvals when present. Treat all results as advisory. An empty list gives no approval evidence. A successful check may reflect observation only and does not satisfy local signature requirements.

A local handoff produces a branch. It does not merge a pull request or establish the identity of a reviewer. Keep required tests and human review rules on the remote. For teams evaluating [Claude Approvals](https://code.claude.com/docs/en/approvals), decide separately which changes require a reviewer other than the author. Agent Control does not enable that service, install a GitHub App or modify repository rules.

## Protect handoff and tool execution

At finish, Agent Control checks changed paths in the commit range from the session base through the proposed tip, including intermediate changes. Review every commit separately for content and secrets.

| Changed path | Behavior |
| --- | --- |
| Filename ending in `.pem` or `.key`, or named `.env` or `.env.*` | Block branch creation even with approval. The exact sample names `.env.example`, `.env.sample` and `.env.template` are exempt. |
| Root paths under `.github/workflows/`, `migrations/`, `src/auth/` or `src/billing/` | Require `finish ID --approve FULL_COMMIT_ID` after review. Required project checks still apply. |

Matching is case-insensitive. A deletion can trigger the same rule as an addition. This policy does not scan file contents or stop a client from making an independent commit or push. If a secret was committed, preserve evidence privately and follow your incident process.

For a client that honors blocking pre-tool hooks, configure `guard --deny-tool TOOL_NAME` in place of `hook` for PreToolUse only. Repeat the flag for each exact tool name. The adapter reads the event on stdin, checks `tool_name` case-insensitively and requires a nonempty call ID, a running session with its lock held and the launched session environment. It also denies requests while paused, held or finished. Use only with clients that require exit zero to proceed. Test your client's handling of errors and timeouts in a disposable session before relying on it. Continue using `hook` for post events. Guard logs denials without saving arguments. It cannot interpret arbitrary commands inside allowed tools or control uninstrumented processes.

### Upgrading from 0.1

Stop clients and preserve a copy of your state first. A log from 0.1 lacks a checksum. Inspect it and compare with a trusted copy before establishing an initial baseline. With the default state location, use `shasum -a 256 "$HOME/.local/state/agent-control/audit.jsonl"` and supply the reviewed digest to `"$AC" baseline --trust-sha256 DIGEST`. This records trust from that point forward. An existing checksum cannot be replaced this way. For unexpected missing or mismatched files, preserve the directory and investigate before proceeding.

## Work across sessions

| Command | Effect |
| --- | --- |
| `list` / `status ID` | Inspect session state, changed file counts, overlaps and dependencies |
| `suggest` | Recommend an available session, preferring changes, interruption and recency |
| `resume ID --client claude` | Open the same worktree with Claude Code. The conversation stays with the original client |
| `start --repo PATH --after ID` | Prepare a snapshot now and block launch and finish until ID finishes. Repeat the flag for more dependencies |
| `pause` / `unpause` | Block or allow new worktrees, launches, branch creation and cleanup in this state directory |
| `dashboard` | Write a static HTML snapshot and print its local path. Run again to refresh |

A dependency orders work. It never imports another branch. Pause leaves running processes alone. Changes remain on disk after the client exits. A released lock paired with a running record indicates an interruption. If setup fails, inspect the session directory and `git worktree list` before retrying.

## Finish safely

1. Review the worktree, run your project's checks, and commit the intended changes there. Inspect **all** new commits for secrets and unrelated files.
2. Run `"$AC" finish ID` for ordinary sessions or use the verified handoff above. This requires a clean checkout, an ancestor relationship to the starting commit, a passing `git diff --check`, and no detected dependency or path conflicts. It records the exact tip as `agent-control/ID` if there are new commits. The original checkout stays in place.
3. Review the local branch before merging or publishing it yourself. No automatic test approval, merge or push occurs.
4. Optional `"$AC" cleanup ID` removes the finished detached worktree using Git's normal safety checks. Local or ignored files and branch changes block cleanup. Finish and cleanup also stop when Git index flags can hide edits, including in sparse checkouts. History and the output branch remain.

Conflicts are conservative path overlaps with the source or another unfinished session in the same Git repository and state directory. Comparisons normalize case and Unicode. They cannot detect semantic conflicts, unsaved editor buffers or other clones. A warning on resume lets you resolve overlap. Finish blocks until it is resolved. Two sessions with overlapping commits may require manually reverting one side or integrating the changes in a separate checkout.

## Storage, audit and removal

By default, private state lives under `~/.local/state/agent-control`. Set `AGENT_CONTROL_HOME` to an absolute path outside your repositories to separate stores. The directory must be owned by you with mode 0700. Keep it in place while worktrees are registered.

Session lifecycle events are recorded locally. For optional tool events, configure a client to send one JSON object on standard input to the absolute executable path with argument `hook`. Launched clients inherit `AGENT_CONTROL_SESSION` and `AGENT_CONTROL_HOME`. Supported events are `PreToolUse`, `PostToolUse` and `PostToolUseFailure` in the `hook_event_name` field. The adapter accepts up to 1 MiB of input per event. It records the event and a truncated SHA-256 digest of `tool_use_id` or `call_id` when present. The observation-only `hook` command does not gate permissions. Missing events can occur. See [security boundaries](SECURITY.md).

Use `python3 install.py update` or `python3 install.py uninstall`. All three installer commands support `--bin DIRECTORY`. Remove any client hook configuration you added before uninstalling. The installer retains worktrees, branches and state. It checks a stored SHA-256 digest before updating or removing a copy. If your copy is locally modified or predates the digest, preserve it and install into a new directory. If another tool uses the same command name, keep using the absolute path.

## Project status

This is a standalone preview. The scope is local verification, containment, auditing and worktree recovery. The license text is [Apache-2.0](LICENSE). See [SECURITY.md](SECURITY.md#report-a-vulnerability) to report a vulnerability privately.
