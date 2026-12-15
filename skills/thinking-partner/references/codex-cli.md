# Codex CLI only

Use this route only when explicitly selected or when Claude Code cannot supply the GPT
reviewer. Check the CLI without spending quota:

```bash
python3 <this skill's directory>/scripts/codex_status.py
```

The 5-hour and weekly windows come from the last logged usage snapshot, not live limits.

- `available` or `unknown` (e.g. API-key auth without a snapshot): proceed after approval.
- `low` (at least 90% used) or `exhausted`: include the reset time in the fallback question.
  Offer waiting, or trying a small diff only on `low`.
- `not-installed` or `not-logged-in`: offer the `codex-setup` skill only if the user wants
  the CLI. Never install or authenticate automatically.

Use the main skill's bounded prompt and authorization rules. If the user chose a specific
model, add `-m <model>` with its Codex ID, not a Claude Code gateway alias. For a GPT author,
verify that the reviewer is a distinct model.

```bash
timeout 540 codex exec -s read-only -C "$repo_root" -o "$answer_file" "$prompt" \
  </dev/null > "$run_log" 2>&1
```

Keep `-s read-only` and close stdin: otherwise `codex exec` can wait forever on the harness's
open pipe. Capture verbose output outside the conversation. Size the timeout to the scope;
540 seconds fits a handful of files. For an approved longer run, use the host's background
mechanism. A growing rollout file under `~/.codex/sessions/YYYY/MM/DD/` indicates activity.

Check the exit status and read the fresh answer file. An empty file or an error is not a
review even if a pipeline exited successfully. Recheck CLI status for updated limits before
asking about fallback. A killed or failed attempt counts against the round budget.
