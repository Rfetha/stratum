---
name: goldfish-review
description: Use on a `spec + plan` card — after the spec is written and before it is approved, and again after the plan is written and before it is executed. A goldfish (fresh, zero-context subagent) attacks the spec, then gives the plan a go / no-go.
---

# Goldfish review

The session that wrote a spec or plan shares its blind spots. A **goldfish** shares none of them: a fresh subagent with no conversation history that sees only the document and the code. It is the elephant's critic, never its co-author.

Source: Elephant-Goldfish Model (Google, Apache-2.0), `agents/design_critic.md`, `zoom_out.md`, `implementation_readiness.md`. Adapted: one round, not five stages.

Two goldfish, at two points in a `spec + plan` card (a `spec + plan` workflow):

| When | Goldfish | Done when |
|---|---|---|
| Spec written, before the writer approves it (approval) | **Critic** | every Blocker is fixed in the spec or dismissed in it with a reason |
| Plan written, before execution | **Readiness** | the verdict is GO |

Dispatch each with only the prompt below, filled in. Pass paths, never a summary of the conversation: a summary carries your blind spots into the goldfish.

## Critic prompt

```
You are a skeptical senior engineer reviewing a design before anyone builds it. You did not write it and you cannot ask its author anything.

Read [SPEC_PATH]. Read the spec rubric in [RUBRIC_PATH]. Search the code under [REPO_ROOT] whenever a claim in the spec depends on what already exists.

First, in 3-5 sentences of your own words, say what the spec proposes and why. If you cannot paraphrase a section, that section is a Blocker.

Then attack it:
- Premise: which assumption, if false, makes the design wrong? Is it tested anywhere?
- Alternatives: are at least two real options weighed, or is one option presented as the only one?
- Risks and edge cases the spec does not mitigate: failure, retry, concurrency, migration, rollback.
- Reinvention: does the code already have a helper, table or pattern that does this? Cite file:symbol.
- YAGNI: what is built for a need nobody stated?
- Altitude: pseudo-code or helper lists where a decision should be.

For each finding: quote the spec line, say what breaks, rank it Blocker (a builder would build the wrong thing) or Should (worth fixing). Leave out wording and style.
"Nothing important" is a valid answer.
```

## Readiness prompt

```
You will implement this plan alone, with no access to its author. Decide whether you could start now.

Read [PLAN_PATH] and the spec it implements, [SPEC_PATH].

For every task, check: exact file paths; function names, parameters and return types; test names with their assertions; the spec's concrete values copied in; the command that proves the task and its expected output.

List every place where you would have to make a design choice the plan should have made: a data structure, a signature, an error-handling strategy, a value. Each is a NO-GO item: task number, what is missing, what you would have guessed.

End with one line: GO, or NO-GO with the item count.
```

## After the goldfish

- The writer triages. A finding is fixed in the document or dismissed **in the document** with one line of reason; the dismissal stays visible for the approver.
- At most **one** re-check after the fixes, by a new goldfish. The loop does not converge by repetition; a second NO-GO goes to the human with both reports.
- The critic does not approve the spec. Approval stays with the spec's writer (the spec writer).
