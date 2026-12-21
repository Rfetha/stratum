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

`<root>` = absolute path of the main checkout. `<run>` = `<yyyymmdd-hhmm>`.

```bash
echo ".swarm/" >> "$(git rev-parse --git-common-dir)/info/exclude"
mkdir -p .swarm/<run>
git worktree add -b swarm/<run>-main .swarm/<run>/main HEAD
git worktree add -b swarm/<run>-<n> .swarm/<run>/w<n> swarm/<run>-main   # per piece
```

The board is `<root>/.swarm/<run>/board.md`. Always pass it to subagents as an absolute
path. Start it with one `goal` line and one `piece` line per piece (files + criteria).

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
| `verdict` | verifier only: `pass <SHA>` or `fail <SHA> <reason>` |

## 5. Dispatch

One subagent per piece from [worker-prompt.md](worker-prompt.md), all in the same
response so they run in parallel. Use the user's configured subagent model.

## 6. Integrate

Read the board. A piece is finished only if it has a `done` line whose SHA exists on its
branch; a worker that returns without one gets re-dispatched once. Merge finished
branches into `.swarm/<run>/main` one at a time and run the tests after each. A conflict
or a new failure goes to a fix worker; you do not edit code yourself.

After a wave, create the next wave's worktrees from the updated `swarm/<run>-main`.

## 7. Verify

Dispatch a fresh subagent from [verifier-prompt.md](verifier-prompt.md) on the final
integration commit. On `fail`, send the reason to a fix worker, then verify again with a
new verifier. After two failed fix rounds stop and report to the user.

## 8. Report

Done means the last board `verdict` is `pass` for the current integration commit. Report:
the branch, what the verifier ran and saw, and everything marked `not checked`. Leave
merging into the user's branch to the user unless they approve it. Then remove the
worktrees (`git worktree remove`); keep the branches and the board.
