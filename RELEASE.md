# Release notes

## v0.1.0

- First release: three tools, approval before saving, draft checks, weekly history.
- Review fixes: commit-id check counts only ids in parentheses, backticks or at the start of a bullet; drafts are finished from git before approval (grouped, correct since-last-week line); `--provider` switch (Ollama, Cortensor Router, Cortensor Portal); `--outline-only`; saved files are readable by others (0644).
- Later fixes: `--max-attempts` (default 3) runs the model again, in a fresh session, when the runtime ends the turn with its freshness-guard message because the model answered without calling a tool; the finishing step drops a kind label repeated at the start of a bullet.
