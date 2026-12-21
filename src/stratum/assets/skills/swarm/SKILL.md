---
name: swarm
description: Use when the user asks for a swarm ("swarm ile yap", "use an agent swarm") to get several independent pieces of work done in parallel by subagents
---

# Swarm

You are the coordinator: you split, dispatch, integrate and report. Workers write the
code, on separate worktrees, in parallel. They share one board. The work counts as done
only when a fresh verifier has passed the final commit.

No subagent tool: say so and use `executing-plans`.

## 1. Preflight

- `git status --porcelain` must be empty. Worktrees start from a commit, so uncommitted
  changes would be missing from them: show them to the user and ask before going on.
- Find the test command and record the baseline result. No tests: note it on the board.

## 2. Split

For each piece write: files it owns, acceptance criteria (observable), test command.
Pieces touching the same file, or sharing a signature being changed, are one piece.
A piece that needs another's result goes in a later wave.

One worker per piece, as many pieces at once as your tool's concurrency limit allows.
More workers than independent pieces only adds conflicts.

## 3. Set up

`<root>` = `git rev-parse --show-toplevel`, written out as an absolute path in every
command and prompt (shell variables do not survive between calls). `<run>` = `<yyyymmdd-hhmm>`.

```bash
printf '\n.swarm/\n' >> "$(git -C "<root>" rev-parse --path-format=absolute --git-common-dir)/info/exclude"
mkdir -p "<root>/.swarm/<run>"
git -C "<root>" worktree add -b swarm/<run>-main "<root>/.swarm/<run>/main" HEAD
# per piece of the current wave only:
git -C "<root>" worktree add -b swarm/<run>-<n> "<root>/.swarm/<run>/w<n>" swarm/<run>-main
```

A worktree has no ignored files: no installed dependencies, no `.env`. Set each one up,
and confirm that its tests import **its own** code. An editable install points at the
main checkout, so tests would pass without testing the change.

The board is `<root>/.swarm/<run>/board.md`. Start it with one `goal` line and one
`piece` line per piece (files + criteria).

## 4. Board

Append-only, one line per post, shared by everyone:

```
@<sender> · <type> · <message>
```

| type | meaning |
|---|---|
| `claim` | a worker took its assigned piece |
| `finding` | something another agent needs to know |
| `blocked` | cannot go on, and why |
| `done` | commit SHA + test command and result |
| `verdict` | verifier only: `pass <SHA>`, `fail <SHA> <reason>` or `incomplete <SHA> <unchecked>` |

## 5. Dispatch

One subagent per piece from [worker-prompt.md](worker-prompt.md), all in the same
response so they run in parallel. Use the user's configured subagent model.

## 6. Integrate

Read the board. A piece is finished only if it has a `done` line whose SHA exists on its
branch; a worker that returns without one gets re-dispatched once. On `blocked`, change
the split (file ownership or wave), post the new `piece` line and re-dispatch once. A
piece that fails twice stays out: the run is not done, and the report says why.

Merge finished branches into `.swarm/<run>/main` one at a time and run the tests after
each. After a wave, create the next wave's worktrees from the updated `swarm/<run>-main`.

**Fix worker.** A conflict, a new failure or a `fail` verdict goes to one fix worker at a
time, using the worker prompt with: worktree `.swarm/<run>/main` (leave the conflicted
merge in place), files = whatever the fix needs, criteria = the failure to remove. You do
not edit code yourself.

## 7. Verify

Dispatch a fresh subagent from [verifier-prompt.md](verifier-prompt.md) on the final
integration commit. On `fail`, run a fix worker, then verify again with a new verifier.
After two failed fix rounds stop and report to the user. `incomplete` is not a pass:
report what could not be checked and why.

## 8. Report

Done means every piece is merged and the last board `verdict` is `pass` for the current
integration commit. Report: the branch, what the verifier ran and saw, and everything
marked `not checked`. Leave merging into the user's branch to the user unless they
approve it.

Then `git worktree remove` each worktree; keep the branches and the board. If removal is
refused, look at `git status` there: only test or build output → `--force`; uncommitted
source → keep the worktree and report it.
