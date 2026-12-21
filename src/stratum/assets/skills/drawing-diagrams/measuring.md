# Measuring a diagram, and the test that pins it

## The trick

A `.drawio` file is XML with a grammar. So is a manifest, a migration, an import statement. **Parse both, compare the sets, fail on a difference.** That is the whole mechanism, and it is why the diagram goes in its own file rather than a fenced block.

```
edges drawn in the .drawio  ==  edges found in the source
```

The test is small because both sides are already machine-readable. What it buys is large: the diagram stops being a claim and becomes a measurement, and it goes red on the day someone changes the code and forgets the picture.

## Where the edges are

| You are drawing | Read | Extract |
|---|---|---|
| Package / crate dependencies | `Cargo.toml`, `package.json`, `go.mod`, `pyproject.toml` | the dependency block, one entry per line or table header |
| Module graph | source files | `import … from "…"` / `use crate::…` / `from … import …` |
| Database schema | migrations, or a live `sqlite_master` / `information_schema` | `CREATE TABLE`, columns, `REFERENCES` |
| Command / route / handler surface | the registration site | the registered names |
| Event wiring | the event-name constants | emitters and listeners by name |
| User journeys | the e2e spec files | **the test names — they already are the journey** |
| Type model | type declarations | fields, and `impl`/`extends`/`implements` |
| Deployment | infrastructure-as-code | resources and the boundaries they sit in |

## Worked example — a dependency graph, pinned

The repo this skill was measured in already had two tests parsing a manifest for a different reason, so the parser was not new work. The extension is one file:

```rust
/// Semadaki kenarlar manifestlerdeki kenarlarla ayni mi.
/// Kirmiziya donduğunde kaybedilen: dokumandaki resmin dogrulugu.
#[test]
fn the_drawn_graph_is_the_real_graph() {
    let drawn = edges_in_drawio(include_str!("../../../docs/diagrams/crate-dependencies.drawio"));
    let real = sibling_dependencies_of_every_crate();

    assert_eq!(
        drawn, real,
        "docs/diagrams/crate-dependencies.drawio bagimlilik grafigini artik anlatmiyor"
    );
}
```

`edges_in_drawio` takes every `mxCell edge="1"`, maps its `source`/`target` ids to the vertices' `value` labels, and skips edges whose style has `dashed=1` — **dashed edges are asserted and deliberately out of scope**. `sibling_dependencies_of_every_crate` reads each manifest's dependency block.

Two things make this honest rather than decorative:

1. **Only solid edges are compared.** Asserted edges have no machine-readable source; testing them would mean asserting your own prose.
2. **Write down the parser's limits in the test's own doc comment** — which blocks it scans, what syntax it would miss. A parser whose blind spots are written down is a guard; one whose blind spots are unknown is a false green.

## Confirm it can fail

Delete an edge cell from the `.drawio` and watch the test go red. Then put it back. A comparison test that has never been seen failing is the exact defect this whole discipline exists to prevent — a green assertion that would pass whether or not its subject existed.

## What cannot be measured

Say so on the diagram instead of quietly implying otherwise.

- **Runtime sequence and process boundaries.** That an agent talks a protocol to another process over stdio is read, not parsed. Dashed, and named a narrative.
- **Cloud architecture without infrastructure-as-code.** If the deployment exists only in someone's intent, the whole diagram is asserted. Draw it, label it, and do not propose a test you cannot write.
- **Anything whose source is a running system.** A live topology is measured by querying it, not by reading the repo — and then the diagram is true of one moment and should carry that moment's date.

## Two things measuring finds that drawing does not

Both of these came out of real runs, and neither was the assignment:

- **A registered command nothing calls.** Comparing the registration list to the call sites found a dead IPC command that had been shipping unnoticed.
- **A guard that scans the wrong surface.** Comparing what a promise-protecting test *scans* against where the promise can actually be broken found a path in another language that the guard never looked at.

Measuring a diagram is cheap. Finding out that the picture and the code disagree is what you are actually buying.
