# stratum

> Layered, harness-agnostic AI-assisted SDLC, workspace-scoped overlays, and shared plain-Markdown knowledge base for coding agents (Claude Code, Antigravity, OpenCode, and Pi). Zero third-party runtime dependencies.

For AI agents: read [llms.txt](./llms.txt) for a complete single-file guide.

## Install (No Git Clone Needed)

```bash
uv tool install git+https://github.com/Rfetha/stratum.git@v1.0.0
stratum install
```

On WSL2 sharing state with Windows:

```bash
uv tool install git+https://github.com/Rfetha/stratum.git@v1.0.0
stratum install --share-with /mnt/c/Users/<you>/.stratum
```

With a workspace overlay (team/company or research rules kept strictly inside one workspace):

```bash
stratum overlay add github:<owner>/<overlay-repo> --workspace ~/work
```

## 4-Layer Architecture (`~/.stratum/`)

- `core/` — Universal methodology, 27 design patterns, 28 skills, and optional Pi examples.
- `overlays/<name>/` — Workspace-scoped rules, skills, MCP, and LSP configs attached via `.git/info/exclude` (never dirties tracked files; uses managed copies inside OneDrive).
- `personal/` — Cross-agent `rules.md` and `skills/` (overrides `core/`, never overwritten by updates).
- `memory/` — Shared plain-Markdown knowledge base (`global/` + `projects/<slug>/` indexed by git remote & paths so switching harnesses never loses context).

## Everyday CLI

```bash
stratum status
stratum inspect [dir]
stratum doctor
stratum update [--core-only | --overlays-only]
stratum backup [dest.zip]
stratum skills list
stratum personal adopt <skill-dir>
stratum overlay {add,list,sync,remove}
stratum memory {path [--init],list,search <query>,link,migrate-claude [--dry-run] [--no-backup]}
stratum upstream {sync,check,outdated,update} [--root <dir>]
```

Scope: stratum is CLI-only by design. There is no TUI; missing queries become new `stratum` subcommands.

## Türkçe Özet

`stratum`, Claude Code, Antigravity (`agy`), OpenCode ve Pi gibi kodlama ajanlarının üstünde duran, sıfır harici bağımlılıklı SDLC + eklenti (overlay) + ortak hafıza katmanıdır. Evrensel çekirdek `~/.stratum/core/`, şirket veya araştırma eklentileri sadece ilgili workspace repolarına (git-dışı `.git/info/exclude` ile), kişisel kurallar `~/.stratum/personal/` altında ve tüm ajanların ortak hafızası `~/.stratum/memory/` altında düz Markdown olarak yaşar.

## License

MIT
