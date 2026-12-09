# FICTIONAL example only

All identifiers, agents, cache settings and observations here are invented. They are not
production advice, private project records or measured benchmark results.

Run `python demo.py` from the repository (or invoke that script by absolute path from any
working directory). It loads only `examples/fictional.json` and creates or reuses the
repository-local, Git-ignored `.demo/`. It never reads another project or seeds new installs.
A non-demo `.demo/` directory or symbolic link is refused rather than overwritten.

The transcript shows agent-a writing a decision, a failed approach and a handoff, releasing
its lease, then agent-b claiming and resuming the task. Agent-b clarifies wording (snapshot),
changes the conclusion (supersedes), searches, checks integrity and releases the completed task.
Repeated runs reuse the same fictional records and leave existing snapshots intact.

`verify` is an integrity check, not evidence that the fictional observations are true.
No external model, network, package installation or API credential is used.
