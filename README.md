# Eight Wave agent skills

Portable skills for coding agents (Claude Code and compatible), extracted from the Eight Wave
engineering workflow. They encode one rule: **a model that did not write the code judges,
your primary agent writes.** If your gateway offers GPT in Claude Code, you can get an
independent review without installing Codex. The reviewer works read-only for one declared
round, and the primary agent verifies every finding against the files before adoption.

## Skills

| Skill | What it does |
|---|---|
| [`codex-setup`](skills/codex-setup/SKILL.md) | Install, authenticate and test the optional standalone Codex CLI on request |
| [`thinking-partner`](skills/thinking-partner/SKILL.md) | Get a second opinion on a diff, design or document from a different model, preferably through Claude Code. Verify each finding and explain acceptance or rejection |
| [`full-review`](skills/full-review/SKILL.md) | Review every change inline, expand only where needed, fix and run project checks. One independent reviewer checks the riskiest parts of the fixed diff. No fan-out (`/code-review` only on request) |
| [`new-spec`](skills/new-spec/SKILL.md) | Create, update, release or archive feature specs and keep the roadmap in sync, in any language and specs folder |
| [`changelog`](skills/changelog/SKILL.md) | User-facing release notes, one file per version, folded into the pending version until it ships |
| [`agent-config-audit`](skills/agent-config-audit/SKILL.md) | Audit what the agents load (context files, skills and their lock, MCP servers, hooks, memory), measure real usage and propose what to fix, prune or hand over to lint and hooks |
| [`de-slopify`](skills/de-slopify/SKILL.md) | Find the tells that make a UI look AI-generated and replace them with precise, element-by-element fixes drawn from the project's design system, never from a house taste |
| [`colleague-messages`](skills/colleague-messages/SKILL.md) | Messages between the agent sessions of two colleagues through Eight Wave Agent Studio, delivered only after the recipient accepts them: set up the MCP tools and the macOS receiver for T3 Code, send and reply, check and remove it |

## Install

```bash
npx skills add 8wavesrl/skills
```

The [skills CLI](https://skills.sh/8wavesrl/skills) detects the agents in your project
(Claude Code, Codex, Cursor and many more), lets you pick the skills interactively, and pins
them in `skills-lock.json`. Prefer a manual copy? The layout is the conventional
`skills/<name>/SKILL.md`:

```bash
git clone --depth 1 https://github.com/8wavesrl/skills /tmp/8wave-skills
# Copy the complete skills, including scripts and references
cp -R /tmp/8wave-skills/skills/full-review /tmp/8wave-skills/skills/thinking-partner .claude/skills/
```

## Renamed skills

A lock that still pins an old name will not find it: remove the old skills and add the new
ones (add `-g` to both commands for a global install).

| Old name | New name | Since |
|---|---|---|
| `review-with-codex` | `full-review` | 2026-10-02 |
| `codex-thinking-partner` | `thinking-partner` | 2026-10-02 |

```bash
npx skills remove review-with-codex codex-thinking-partner
npx skills add 8wavesrl/skills
```

## Review scope

`full-review` covers the entire reviewable diff, not every line of every touched file. Above
2,000 changed lines it proposes a split before loading the patch. The independent reviewer
gets one brief, normally up to 400 lines of patch and context. The report distinguishes that
scope from the primary review. Security and data protection still require independent coverage
of the affected paths before commit.

## Choosing a reviewer

- `thinking-partner` checks the models available in Claude Code first. If your gateway lists
  GPT in `/model`, Claude can ask GPT for a review without a separate installation or login.
  If GPT wrote the code, prefer Claude for the review. Both use a fresh context.
- With gateway discovery enabled (`CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY=1`),
  [`gateway_models.py`](skills/thinking-partner/scripts/gateway_models.py) lists the cached
  display names and IDs for the configured gateway without making any network requests.
- The [Codex CLI](https://github.com/openai/codex) is an optional route to GPT. Only that
  route uses the Codex login and quota check. `codex-setup` walks through it on request.
- Review calls can send repository content to another vendor and consume quota even through
  a gateway. The skills ask for authorization and do not silently switch reviewers or routes.

## License

MIT, copyright 8 wave S.r.l.
