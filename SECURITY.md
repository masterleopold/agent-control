# Security boundaries

Use trusted repositories and clients. Git worktrees share objects, configuration and refs. Clients run with the permissions of your account and can access other files, authentication material and network resources. Git filters and hooks can execute code. Use a separate restricted environment for untrusted work.

Locks coordinate cooperating processes. They cannot prevent external Git operations, malicious edits or races with other programs. The pause switch is cooperative. It does not stop an existing subprocess. Do not treat path overlap checks as a merge guarantee.

The state directory contains absolute paths, repository metadata, worktrees, event timestamps and session IDs. Audit records are editable by the same account. HTML snapshots can reveal repository names and activity. Keep them private. Logs are retained until you remove them. Stop all clients and check for registered worktrees before moving state.

## Limits of local controls

A client running as you can change state, refs, hooks, tests and approval records or bypass the CLI. A project command runs with your permissions. Review it and its dependencies first. Use a separate account or a sandbox when isolation is required.

Quarantine and pause affect future cooperating operations. Neither kills processes or reverses changes already applied. A recovery worktree shares the original repository. Review the base and Git configuration before running code there.

The local SHA-256 file detects a mismatch between two files. A crash between writes can cause a mismatch. Anyone able to edit both files can replace both. Preserve the entire store and compare it with a trusted external copy. Avoid resetting a checksum to clear an alert. A missing hook, an unmatched call and a failed project check each require investigation. The check command and its output are not retained in the audit log.

## Monitoring and enforcement boundaries

Store trusted anchors outside the client account. For example, a separate operator can retain a dated copy of each reviewed anchor on offline storage. A local watch process can stop, be replaced or lose its in-memory anchor. Monitor its heartbeat independently. A missing sample, an unavailable store or a failed comparison warrants investigation. The monitor reads the full log each time. Allow for log size when choosing its interval and timeout.

Guard requires a client that blocks on hook failures. Test missing IDs, unavailable executables and timeouts in that client. The CLI cannot enforce client behavior. Handoff rules apply to visible Git history in a trusted repository. File names alone cannot identify every secret or risky operation. Review actual changes and retain a separate authorization boundary for publishing.

Local policy, review labels, the watch lock and heartbeat are all under the same account. A heartbeat confirms recent monitor activity only. Check it from an independently scheduled process and alert on missing checks. The optional anchor file must be protected separately from both the log and the policy. Check its age and provenance before trusting it. A stale anchor cannot attest to changes after its recorded prefix.

## Risk and signatures

Use trusted Git history, client executables and OpenSSH binaries. Two different keys do not establish that two independent people hold them. Protect the policy and signing keys outside the agent account. Compare the manifest against an independently obtained diff before signing. Local signatures do not attest to who wrote the change, ran the tests or approved the remote pull request. A signature remains reusable for the same manifest. Review key rotation and revocation outside this CLI.

Treat path-based classifications as fallible. Even documentation can affect a build, contain sensitive data or change agent instructions. Keep independent remote controls for publishing and deployment. The optional GitHub query reads check runs only. Check titles and display names do not authenticate a reviewer.

The advisory scanner processes committed patches locally. It has no visibility into uncommitted changes or external effects. A partial or missing scan requires independent review. Keep the label files and dashboard private. Assign human reference labels without seeing automated predictions. Do not use a model-generated label file as evidence of human approval.

## Report a vulnerability

[Report a vulnerability privately on GitHub](https://github.com/masterleopold/agent-control/security/advisories/new). Please keep security reports out of public issues and pull requests.

Include the affected commit or version, your OS, Python and Git versions, the impact and steps to reproduce in a disposable repository. Use synthetic data. Omit credentials, local paths, private source, session logs and dashboard snapshots.

## Before using a release

Inspect the source or compare the archive with a trusted copy. The installer's embedded digest helps prevent accidental replacement of local edits. Anyone able to change the program can also replace its digest. Keep your executable and state directories private, use trusted entries in PATH and avoid running the CLI as an administrator.

Review every commit before sharing an output branch. Finish retains intermediate commits, including any files that were added and later removed. The hook accepts only the documented event types and records a digest of the call identifier. It does not authenticate the sender. Treat events as local diagnostics.

The advisory scan parses Python and tokenizes JavaScript and TypeScript without executing committed code. It inspects up to 24 file revisions across these languages, 256 KiB each and 2 MiB total, with a 30,000-node limit per Python syntax tree and 30,000 tokens per script. Parse errors and exceeded limits yield incomplete evidence. The scan cannot verify recipient authorization or prove that a value has been sanitized.
