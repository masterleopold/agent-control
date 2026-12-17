# Security boundaries

Use trusted repositories and clients. Git worktrees share objects, configuration and refs. Clients run with the permissions of your account and can access other files, authentication material and network resources. Git filters and hooks can execute code. Use a separate restricted environment for untrusted work.

Locks coordinate cooperating processes. They cannot prevent external Git operations, malicious edits or races with other programs. The pause switch is cooperative. It does not stop an existing subprocess. Do not treat path overlap checks as a merge guarantee.

The state directory contains absolute paths, repository metadata, worktrees, event timestamps and session IDs. Audit records are editable by the same account. HTML snapshots can reveal repository names and activity. Keep them private. Logs are retained until you remove them. Stop all clients and check for registered worktrees before moving state.

For this local preview, report issues privately to the person who supplied your copy. A public reporting channel has not been configured. Never include credentials, real session data or private source in a public report.

## Before using a release

Inspect the source or compare the archive with a trusted copy. The installer's embedded digest helps prevent accidental replacement of local edits. Anyone able to change the program can also replace its digest. Keep your executable and state directories private, use trusted entries in PATH and avoid running the CLI as an administrator.

Review every commit before sharing an output branch. Finish retains intermediate commits, including any files that were added and later removed. The hook accepts only the documented event types and records a digest of the call identifier. It does not authenticate the sender. Treat events as local diagnostics.
