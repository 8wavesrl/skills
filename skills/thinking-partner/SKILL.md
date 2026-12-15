---
name: thinking-partner
description: Get a read-only second opinion on a diff, design or document from a different model. Check Claude Code's gateway first, including GPT. The Codex CLI is optional. Use for "chiedi a GPT", "chiedi a codex", "sentiamo codex", "secondo parere", "thinking partner" or an independent review step.
---

# Thinking partner

The reviewer judges; the primary agent writes. Default to **one reviewer, one round**, not
one per question, file or chunk. Use fresh context and a different underlying model. Two
aliases for the same model do not count.

## 1. Select the reviewer

Honor an explicit model or tool choice. Otherwise prefer a different vendor for different
blind spots: GPT for a Claude author, Claude for a GPT author, even inside Claude Code.
If "ask Codex" is ambiguous, name the proposed route when asking for approval.

- Use a known, permitted model ID or the host's model list (`/model` in Claude Code). For
  gateway discovery, if needed, inspect the local cache without calling a model:

  ```bash
  python3 <this skill's directory>/scripts/gateway_models.py
  ```

  Match the author's ID too. A `claude-` ID can display as GPT. Use the `display_name` and
  known mapping to identify the vendor, exclude image models and pass the exact `id` to the
  launcher. The cache may be stale or missing. Check the host's allowed models; never guess.
- For GPT through Claude Code, skip all Codex checks, login and installation. The CLI's
  quota says nothing about the gateway. Only consult [the CLI guide](references/codex-cli.md)
  if the user requests that CLI or Claude Code cannot supply the GPT reviewer.
- If unavailable, ask once. Offer another available vendor, the strongest distinct model of
  the author's vendor (more correlated errors, never a small tier), or skipping with the
  consequence for any review gate. Never silently change model or route.

## 2. Bound the brief before calling

Choose one to three concrete questions. Name suspect paths, not your verdict. Attach only
the relevant spec clauses, changed behavior and fixes to check. A migration and its two
callers can settle a concurrency question without the entire service or its test logs.

For code review, budget **400 lines total** for the filtered post-fix diff and supporting
excerpts by default. Include the whole patch if it fits. Otherwise select coherent hunks by
risk, including deletions, and name what is outside the brief. Never take the first 400 lines
or start another reviewer for the rest. If sensitive paths cannot fit, request a larger
single round or leave verification incomplete. Do not trade away a commit gate.

Give the material once, inline **or** as a scoped file. No transcript, raw logs, full spec
or directory tour. Include this boundary in the prompt:

```text
You are the independent reviewer. Review the supplied material yourself, read-only.
Do not load skills, delegate, run checks, ask permission or consult external services.
Answer <questions>. Check <fixes> against <contract>. If needed, read at most two
additional excerpts of up to 60 lines each from <named paths>. Then stop and name gaps.
Reply in <language>, target 12 lines. One line per finding: location, trigger, impact.
Do not omit material defects to fit. If none, say so. No rewrites or recap.
```

## 3. Authorize and run

Name the model, route, scope and round limit. Even through a proxy, calls can send repository
content to another vendor and spend quota. Ask and wait unless the user already authorized
that specific use. Respect stricter project or user rules. Gateway access is not consent.

In Claude Code use a fresh read-only agent (such as `Plan`) with an explicit `model` if it
can select the exact reviewer. Never `fork`: it inherits the model and conversation.

If the agent tool only accepts built-in aliases, a gateway ID may still work via `claude -p`
where the host permits it. From the repo root, set a host timeout and send the brief on
stdin. For a self-contained brief, disable tools and omit the extra lookup allowance:

```bash
claude -p --model "$model_id" --tools "" --strict-mcp-config --disable-slash-commands \
  < "$brief_file" > "$answer_file"
```

If targeted lookups are needed, use `--tools "Read,Grep,Glob"` instead. For a separate
patch file, name it in the prompt and grant `--add-dir "$scratch"` for its private directory.
The reviewer has no Bash: prepare the scoped diff yourself, including relevant untracked
files and the caller's base and exclusions. For Codex use the CLI guide instead.

## 4. Verify the answer

An error, timeout, empty reply or fallback to the author model is not a review. Count the
attempt and ask before retrying. Another round needs new material and approval.

Treat every finding as a hypothesis. Check the cited lines, adopt what survives and explain
rejections briefly. Report the actual model, route, scope and gaps. Never present a targeted
check as independent verification of the full diff.
