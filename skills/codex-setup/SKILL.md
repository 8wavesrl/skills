---
name: codex-setup
description: Install, authenticate and test the optional OpenAI Codex CLI for read-only reviews. Use when the user explicitly wants the standalone CLI ("installa Codex", "configura la CLI di Codex") or chooses it as a fallback. A GPT review or a missing codex command alone does not require setup.
---

# Codex setup

If the goal is just a GPT second opinion, check Claude Code's `/model` or the gateway catalog
in the `thinking-partner` skill first. When a suitable GPT model is available there, stop
setup and follow `thinking-partner` for approval and review through Claude Code. No Codex
binary, login or smoke test is needed.

Proceed below only if the user requested the CLI itself or chose it as a fallback. A missing
command is not permission to install software.

## 1. Check what is already there

```bash
codex --version && codex login status
```

If both succeed, skip to the smoke test. If only login is missing, skip to step 3.
`codex doctor` diagnoses a broken install.

## 2. Install

```bash
npm install -g @openai/codex
```

Requires Node 18+. After install re-run `codex --version`. The calls in `thinking-partner`
wrap codex in `timeout`, which stock macOS lacks: `brew install coreutils` provides it.

## 3. Authenticate

Two options, pick with the user (it is their account and their quota):

- ChatGPT account (OAuth, opens a browser): `codex login`
- API key, without ever pasting it in a command line or chat:
  `printenv OPENAI_API_KEY | codex login --with-api-key`

Verify with `codex login status`. Never ask the user to paste the key into the conversation.

## 4. Smoke test, read-only

This spends CLI quota. Get the user's go-ahead before running it.

```bash
codex exec -s read-only --ephemeral --skip-git-repo-check "Reply with exactly: OK" </dev/null
```

Expect `OK` in the final message. `--ephemeral` keeps the test out of session history.
`</dev/null` keeps it from hanging when run from an agent, whose stdin never closes.

## Defaults that matter

- Every advisory call uses `-s read-only`: Codex judges, the primary agent writes.
- Calls spend the user's quota and send repository content to OpenAI: get the user's go-ahead
  before the first call in a project, and respect whatever standing rule they set.
- Long runs: wrap in a timeout or run in background; capture the final answer with
  `-o <file>` (`--output-last-message`) instead of scraping the log.
- User config lives in `~/.codex/config.toml`; do not edit it without being asked.

For how to actually consult it, see the `thinking-partner` skill.
