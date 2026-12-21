# Families, dialects, and naming the relationship

UML's lasting contribution is not its notation — almost nobody draws strict UML any more. It is three habits, and they survive in draw.io unchanged.

## Habit 1 — structure or behaviour, decide before you draw

UML splits every diagram into two halves, and the half decides the shape:

- **Structural** — what exists and how it is connected. True at rest. *Component, package, class, deployment, ER.*
- **Behavioural** — what happens over time. Only true while running. *Sequence, state, activity, use case.*

Drawing a behaviour with a structural shape is the most common diagram error: a call sequence rendered as boxes-and-arrows loses the one thing it exists to show, which is **order**.

**But do not map this onto provenance.** Structural is not a synonym for measured. An end-to-end user journey is behavioural and **measurable** — the spec files declare it. A cloud architecture is structural and often only **asserted** — unless infrastructure-as-code exists to read. The family fixes the shape; the *source* fixes the evidence.

## Habit 2 — name the relationship, never draw an anonymous line

UML distinguishes these, and the distinction is what carries information:

| Relationship | Means | draw.io edge style (UML) | Elsewhere |
|---|---|---|---|
| **Dependency** | A uses B; B can change under A | `dashed=1;endArrow=open;` | label the edge `uses` |
| **Association** | A holds a reference to B | `endArrow=open;` | label with the role |
| **Aggregation** | A groups B; B outlives A | `startArrow=diamondThin;startFill=0;endArrow=none;` | label `groups` |
| **Composition** | A owns B; B dies with A | `startArrow=diamondThin;startFill=1;endArrow=none;` | label `owns` |
| **Generalization** | B is an A | `endArrow=block;endFill=0;` | label `is a` |
| **Realization** | B implements interface A | `dashed=1;endArrow=block;endFill=0;` | label `implements` |

Outside a class diagram the arrowheads carry no vocabulary — so **put the verb on the edge label** (`value`). An unlabeled `app → store` says nothing; `app → store` labeled `writes` says the thing you learned by reading the code.

Multiplicity where it changes the meaning: ER edges `endArrow=ERzeroToMany` (one reading, zero or more entries) is a different system from `ERoneToMany` (one or more).

## Habit 3 — one abstraction level per diagram

A crate, a function and a button do not belong in the same picture. Pick the altitude the question is asked at and hold it. If you need two altitudes, that is two diagrams, and the seam between them is usually a real boundary in the system — a process, an IPC surface, a network hop.

Related: mark the **system boundary** and who the **actors** are. What is inside the thing you are describing, and what is outside it and merely talked to.

## Choosing the shape

Stay with draw.io's core libraries (General, UML, Entity Relation, AWS4 for cloud). Every viewer that opens `.drawio` ships them; a third-party library renders as broken placeholders elsewhere.

| Question | Family | draw.io | Typically measured from |
|---|---|---|---|
| What parts exist, what depends on what | Component · Package | rectangles + edges | manifests, `import` statements |
| What types exist and how they relate | Class | UML `swimlane` class boxes + UML edge styles | type declarations |
| Who calls whom, in what order | Sequence | UML lifelines (`umlLifeline`) + messages | call sites (partly) |
| What states a thing has, and its transitions | State | rounded rectangles, initial/final dots | enum + transition functions (partly) |
| What steps a process takes, with branches | Activity | rounded rectangles, `rhombus` only for a real decision | code paths (partly) |
| What a user can do, end to end | Use case · Activity | actor + activity flow | **e2e spec files — the test names are the journey** |
| What tables exist and how they relate | ER | `swimlane` tables + ER edge styles | migrations / DDL |
| What runs where, and what crosses a boundary | Deployment · Cloud | AWS4 icons + one container per boundary | infrastructure-as-code, if any |
| What emits an event and what listens | — (emitter → listener) | rectangles + labeled edges | **event name constants** |

**Cloud and deployment are a first-class family, not a footnote.** Draw them with one container per boundary — region, VPC, account, cluster, process — and AWS4 icons for the resources. For AWS, the `aws-architecture-diagram` skill carries the icon set and its validation.

Containers are how you draw a boundary in every family. One level. Two levels of nesting is the point at which you should have split the file.
