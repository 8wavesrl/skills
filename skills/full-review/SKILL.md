---
name: full-review
description: Review the full diff before commit for regressions, readability, duplication and pre-existing defects. Review inline, fix and run project checks, then get one focused read-only verification from a different model. Use for "fai la review", "lancia la review", "full review" or a review before commit or PR.
---

# Full review

Cover every in-scope change once. A one-line edit to a large file does not require reading
that file twice. Review inline, in this context. No parallel reviewers or agent per file.

## 1. Size the change before loading it

```bash
git status --short --untracked-files=all
git diff --numstat HEAD
```

Diffing against `HEAD` covers staged and unstaged edits. For a branch review use the merge-base
with the target branch. Keep the requested scope and base throughout. Count additions plus
deletions. Include untracked source in scope (`wc -lc`): Git leaves it out of the diff.

Exclude generated output, lockfiles, migration snapshots and recorded fixtures from line
review, not hand-written migrations or tests. Check whether excluded changes are expected
(e.g. lockfile vs manifest). Inspect anomalies. Apply the same exclusions to the verifier.

**Large changes:** above 2,000 reviewable changed lines, or a huge single line, report the
size and propose a split by feature before loading the patch. Wait for a choice unless the
user already approved that scope at that size. Never report a partial review as complete.

## 2. Review the patch, expand on evidence

```bash
git diff -U2 HEAD -- . ':!pnpm-lock.yaml' ':!*_snapshot.json' ':!dist/'
```

Adapt the example to the scope. Group related files. Read all reviewable hunks, including
removals, plus in-scope untracked sources. A tracked addition is already in the patch.
Reuse current evidence in context rather than reopening the same code.

- **Regressions:** trace changed contracts to callers, tests and relevant spec clauses.
  Check both sides of the diff for changes to access, ownership, data exposure or deletion.
  Removing an owner filter or opening CORS is sensitive even if it changes one line.
- **Readability and duplication:** can a maintainer understand the change? Search for an
  existing implementation of the changed behavior, not every similar pattern in the repo.
- **Pre-existing defects:** check the affected paths. Fix relevant bugs; record unrelated
  ones with a reason where the project tracks them, without starting a second audit.

For missing context, search by symbol and read the enclosing block or a specific caller.
Stop when the question is answered. Read a whole file only when necessary to trace behavior.
Follow sensitive paths end to end; if a limit prevents that, flag the gap and block commit.

Claude Code's built-in `code-review` fans out and can spend the budget in minutes. Only run
it on explicit request, at the named level or explicitly `low` (an omitted level reuses the
last one). Never `--fix` or `--comment`. Verify its claims yourself. It does not replace step 5.

## 3. Fix before verification

Fix confirmed defects now. Check the actual changed lines after each edit, not just tool
success. Review any new hunks your fixes introduce. Keep one line per finding (location,
defect, fix) for the verifier and final report. Do not rescan unchanged files.

## 4. Run the project's definition of done

Run every required check. Use scoped checks only where the project defines them. If the
checks are undocumented, ask. Where mocks miss the real contract, check the local database
or production build as appropriate. Capture logs outside the repo:

```bash
<check> > <scratch>/<check>.log 2>&1; echo "exit $?"
```

Read summaries and specific failures only. Piping into `tail` hides the check's exit code.

## 5. Verify the remaining risks

Decide before loading another skill or looking up models. For purely non-behavioral changes
(copy, formatting, comments), recommend skipping even with standing approval. The user decides.
Classify by effect, not extension or line count. Prompts and configuration can change behavior.

**Security or data protection requires independent verification before commit.** Never
recommend skipping. A different model of the same vendor in a fresh context qualifies.
A skip, failed call or uncovered sensitive path leaves the commit blocked.

For a verification, follow the `thinking-partner` skill. One read-only round for the entire
review, not per group. Use the filtered **post-fix** patch. Within the brief's input budget,
prioritize sensitive paths, changed contracts and fixes that need a second look. Include the
relevant entries from step 3. Ask what still breaks, not for a repeat of steps 1 through 4.
Check every claim against the code, including mild observations with serious consequences.

## 6. Close

Fix verified issues, confirm the edits and rerun checks they could invalidate. Report briefly:
coverage and any gaps, fixes and rejected findings with reasons, verifier model and route
(full patch or named subset) or skip decision, actual check results and any commit blocker.
Never imply a skipped check passed. Do not commit unless the user asks.
