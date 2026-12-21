"""stratum CLI entry point."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from stratum import __version__
from stratum.agents import inspect_directory, run_doctor, wire_global_agents
from stratum.backup import create_backup
from stratum.core import (
    adopt_personal_skill,
    core_dir,
    ensure_personal,
    materialize_core,
    overlays_dir,
    resolve_skill_sources,
    setup_shared_home,
)
from stratum.lock import (
    SyncError,
    build as lock_build,
    check as lock_check,
    github_fetch,
    github_resolve,
    load_lock,
    outdated as lock_outdated,
    update as lock_update,
)
from stratum.memory import (
    get_memory_path,
    link_claude_memory,
    list_memories,
    migrate_claude_memories,
    search_memories,
)
from stratum.overlay import (
    OverlayError,
    add_overlay,
    check_semver,
    remove_overlay,
    sync_overlays,
)
from stratum.state import CoreState, load_state, save_state

CORE_REPO = "Rfetha/stratum"


def _fmt_time(ts: float) -> str:
    if ts <= 0:
        return "-"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def _latest_github_tag(repo: str) -> str | None:
    url = f"https://api.github.com/repos/{repo}/tags?per_page=10"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            tags = json.loads(resp.read().decode("utf-8"))
        for t in tags:
            name = t.get("name", "")
            if name.startswith("v") and name[1:].count(".") == 2:
                return name
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None
    return None


def _cmd_install(args: argparse.Namespace, home: Path) -> int:
    warnings: list[str] = []
    if args.share_with:
        warnings += setup_shared_home(home, Path(args.share_with))
    ensure_personal(home)
    dev_src = Path(args.dev).resolve() if args.dev else None
    materialize_core(home, dev_source=dev_src)

    state = load_state(home)
    state.core = CoreState(
        version=__version__,
        mode="dev" if dev_src else "packaged",
        dev_source=str(dev_src) if dev_src else None,
        shared_home=str(Path(args.share_with).resolve()) if args.share_with else None,
    )
    save_state(home, state)

    warnings += wire_global_agents(
        home,
        replace_links=args.replace_links,
        with_pi_extensions=args.with_pi_extensions,
    )

    if args.overlay:
        if not args.workspace:
            print("error: --overlay requires --workspace", file=sys.stderr)
            return 2
        rec, ov_warnings = add_overlay(
            home,
            args.overlay,
            Path(args.workspace),
            ref=args.ref,
            dev=bool(args.dev and args.overlay.startswith("local:")),
        )
        warnings += ov_warnings
        print(f"overlay '{rec.name}' v{rec.version}: attached to {len(rec.attached_repos)} repo(s)")

    print(f"stratum v{__version__} installed ({state.core.mode}) at {core_dir(home)}")
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    return 1 if warnings else 0


def _cmd_status(args: argparse.Namespace, home: Path) -> int:
    state = load_state(home)
    c = state.core
    core_line = f"v{c.version} ({c.mode})" if c else "not installed"
    if c and c.shared_home:
        core_line += f" [shared: {c.shared_home}]"
    skills = resolve_skill_sources(home)
    core_cnt = sum(1 for src, _ in skills.values() if src == "core")
    personal_cnt = sum(1 for src, _ in skills.values() if src == "personal")
    mems = list_memories(home)
    total_md = sum(m.md_count for m in mems)

    print(f"Core:     {core_line}")
    print(f"Skills:   {core_cnt} core, {personal_cnt} personal")
    print(f"Overlays: {len(state.overlays)}")
    for ov in state.overlays.values():
        pin = f" (core pin {ov.core_pin})" if ov.core_pin else ""
        print(f"  - {ov.name} v{ov.version}{pin}: {len(ov.attached_repos)} repo(s) in {len(ov.workspaces)} workspace(s)")
    print(f"Memory:   {len(mems)} namespace(s), {total_md} markdown file(s)")
    return 0


def _cmd_inspect(args: argparse.Namespace, home: Path) -> int:
    info = inspect_directory(home, Path(args.dir))
    print(f"Directory: {info['directory']}")
    print(f"OneDrive:  {'yes' if info['onedrive'] else 'no'}")
    ov_label = info["overlay"] or "none (core only)"
    if info["skill_mode"]:
        ov_label += f" [skills: {info['skill_mode']}]"
    print(f"Overlay:   {ov_label}")
    print(
        f"Skills:    {info['core_skill_count']} core, {info['personal_skill_count']} personal"
        + (f", {len(info['overlay_skills'])} overlay ({', '.join(info['overlay_skills'])})" if info["overlay_skills"] else "")
    )
    print(f"MCP:       {info['mcp_status']}")
    print(f"Memory:    {info['memory_path']} ({len(info['memory_files'])} .md)")
    print("Rules:")
    for agent, files in info["rules"].items():
        print(f"  {agent}: {', '.join(files)}")
    return 0


def _cmd_doctor(args: argparse.Namespace, home: Path) -> int:
    report = run_doctor(home)
    for err in report.errors:
        print(f"error: {err}", file=sys.stderr)
    for warn in report.warnings:
        print(f"warning: {warn}", file=sys.stderr)
    for note in report.info:
        print(f"info: {note}")
    if report.is_clean:
        print("doctor: clean")
        return 0
    return 1


def _cmd_update(args: argparse.Namespace, home: Path) -> int:
    warnings: list[str] = []
    state = load_state(home)

    if not args.overlays_only:
        dev_src = Path(state.core.dev_source) if state.core and state.core.mode == "dev" and state.core.dev_source else None
        materialize_core(home, dev_source=dev_src)
        ensure_personal(home)
        warnings += wire_global_agents(home)
        latest = _latest_github_tag(CORE_REPO)
        if latest and latest.lstrip("v") != __version__:
            compatible = all(
                check_semver(latest, ov.requires_core) for ov in state.overlays.values()
            )
            if compatible:
                print(
                    f"newer core available: {latest} (installed: v{__version__})\n"
                    f"  uv tool install --force git+https://github.com/{CORE_REPO}.git@{latest}"
                )
            else:
                print(
                    f"newer core {latest} exists, held back by an installed overlay's requires_core"
                )

    if not args.core_only:
        warnings += sync_overlays(home, refetch=True)

    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print("update complete")
    return 1 if warnings else 0


def _cmd_backup(args: argparse.Namespace, home: Path) -> int:
    dest = Path(args.dest).resolve() if args.dest else None
    out = create_backup(home, dest)
    print(str(out))
    return 0


def _cmd_overlay(args: argparse.Namespace, home: Path) -> int:
    if args.overlay_cmd == "add":
        rec, warnings = add_overlay(
            home,
            args.source,
            Path(args.workspace),
            ref=args.ref,
            dev=args.dev,
            dry_run=args.dry_run,
        )
        prefix = "[dry-run] " if args.dry_run else ""
        print(f"{prefix}overlay '{rec.name}' v{rec.version}: {len(rec.attached_repos)} repo(s)")
        for r in rec.attached_repos.values():
            print(f"  - {r.path} ({len(r.managed_files)} item(s), skills={r.skill_mode})")
        for w in warnings:
            print(f"warning: {w}", file=sys.stderr)
        return 1 if warnings else 0

    if args.overlay_cmd == "list":
        state = load_state(home)
        if not state.overlays:
            print("no overlays installed")
            return 0
        for ov in state.overlays.values():
            print(f"{ov.name} v{ov.version} | source={ov.source} | core={ov.requires_core} | repos={len(ov.attached_repos)}")
            for ws in ov.workspaces:
                print(f"  workspace: {ws}")
        return 0

    if args.overlay_cmd == "sync":
        warnings = sync_overlays(home, name=args.name, refetch=False)
        for w in warnings:
            print(f"warning: {w}", file=sys.stderr)
        print("overlay sync complete")
        return 1 if warnings else 0

    if args.overlay_cmd == "remove":
        warnings = remove_overlay(home, args.name)
        for w in warnings:
            print(f"warning: {w}", file=sys.stderr)
        print(f"removed overlay '{args.name}'")
        return 0
    return 2


def _cmd_skills(args: argparse.Namespace, home: Path) -> int:
    sources = resolve_skill_sources(home)
    state = load_state(home)
    for name in sorted(sources):
        src_kind, _ = sources[name]
        print(f"{name:<32} {src_kind}")
    for ov_name in sorted(state.overlays):
        sdir = overlays_dir(home) / ov_name / "skills"
        if sdir.is_dir():
            for d in sorted(sdir.iterdir()):
                if d.is_dir() and (d / "SKILL.md").is_file():
                    print(f"{d.name:<32} overlay:{ov_name}")
    return 0


def _cmd_personal(args: argparse.Namespace, home: Path) -> int:
    name, dest = adopt_personal_skill(home, Path(args.dir).resolve())
    warnings = wire_global_agents(home)
    print(f"adopted personal skill '{name}' -> {dest}")
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    return 1 if warnings else 0


def _cmd_memory(args: argparse.Namespace, home: Path) -> int:
    if args.memory_cmd == "path":
        # Pure stdout: only the canonical directory path so agents can parse reliably.
        print(str(get_memory_path(home, Path(args.dir), init=args.init)))
        return 0

    if args.memory_cmd == "list":
        rows = list_memories(home)
        if not rows:
            print("no memory entries yet")
            return 0
        for row in rows:
            linked = "linked" if row.claude_linked else ("global" if row.slug == "global" else "unlinked")
            print(f"{_fmt_time(row.last_modified)}  {row.md_count:>3} md  {linked:<8}  {row.slug}")
        return 0

    if args.memory_cmd == "search":
        hits = search_memories(home, args.query)
        for h in hits:
            print(f"{h.slug} | {h.rel_file}:{h.line_no}: {h.line_text}")
        return 0 if hits else 1

    if args.memory_cmd == "link":
        link, target = link_claude_memory(home, Path(args.dir))
        print(f"linked {link} -> {target}")
        return 0

    if args.memory_cmd == "migrate-claude":
        rep = migrate_claude_memories(
            home,
            dry_run=args.dry_run,
            keep_backup=not args.no_backup,
            include_temp=args.include_temp,
        )
        label = "dry-run" if rep.dry_run else "migrated"
        moved = [a for a in rep.actions if a.status in ("planned", "migrated")]
        skipped = [a for a in rep.actions if a.status == "skipped"]
        print(f"{label}: {len(moved)} project(s), {len(skipped)} skipped, {rep.conflict_count} conflict(s)")
        for a in moved:
            sib = " +sibling" if a.has_sibling_memory else ""
            conf = f" [conflicts={a.conflicts}]" if a.conflicts else ""
            print(f"  {a.claude_key} -> {a.slug} ({a.file_count} files{sib}){conf}")
        for err in rep.errors:
            print(f"error: {err}", file=sys.stderr)
        return 1 if rep.errors else 0
    return 2


def _cmd_upstream(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    lock_path = root / "skills.lock"
    cfg = load_lock(lock_path)
    if args.upstream_cmd == "sync":
        lock_build(root, cfg, github_fetch)
        return 0
    if args.upstream_cmd == "check":
        diffs = lock_check(root, cfg, github_fetch)
        for d in diffs:
            print(d)
        if diffs:
            print("skills.lock differs from skill tree; run `stratum upstream sync`.", file=sys.stderr)
        return 1 if diffs else 0
    if args.upstream_cmd == "outdated":
        changed = lock_outdated(cfg.entries, github_resolve)
        for e, sha in changed:
            print(e.name, e.repo, e.commit, sha)
        return 1 if changed else 0
    if args.upstream_cmd == "update":
        changed = lock_update(root, lock_path, args.names, github_resolve, github_fetch)
        for e, sha in changed:
            print(e.name, e.repo, e.commit, sha)
        return 0
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stratum",
        description="Layered, harness-agnostic AI-assisted SDLC, overlays, and shared knowledge base.",
    )
    parser.add_argument("--version", action="version", version=f"stratum {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_inst = sub.add_parser("install", help="Install core and wire all 4 agents globally")
    p_inst.add_argument("--dev", help="Link core to a local stratum repo checkout")
    p_inst.add_argument("--share-with", help="Symlink personal/ and memory/ to a shared directory (e.g. WSL -> /mnt/c/.../.stratum)")
    p_inst.add_argument("--replace-links", action="store_true", help="Replace foreign skill links")
    p_inst.add_argument("--with-pi-extensions", action="store_true", help="Copy official Pi example extensions if missing")
    p_inst.add_argument("--overlay", help="Optional overlay source to attach during install")
    p_inst.add_argument("--workspace", help="Workspace directory for --overlay")
    p_inst.add_argument("--ref", help="Optional git ref/tag for --overlay")

    sub.add_parser("status", help="Overview of all 4 stratum layers")

    p_insp = sub.add_parser("inspect", help="Inspect effective rules, skills, overlay, and memory for a directory")
    p_insp.add_argument("dir", nargs="?", default=".", help="Directory to inspect")

    sub.add_parser("doctor", help="Check links, agent wiring, plugin collisions, and memory status")

    p_upd = sub.add_parser("update", help="Check core updates, refresh overlays, and attach newly cloned repos")
    p_upd.add_argument("--core-only", action="store_true")
    p_upd.add_argument("--overlays-only", action="store_true")

    p_bak = sub.add_parser("backup", help="Archive personal/, memory/, and state.json to a zip file")
    p_bak.add_argument("dest", nargs="?", help="Optional output zip path")

    p_ov = sub.add_parser("overlay", help="Manage workspace-scoped overlays")
    ov_sub = p_ov.add_subparsers(dest="overlay_cmd", required=True)
    p_ov_add = ov_sub.add_parser("add", help="Fetch and attach an overlay to a workspace")
    p_ov_add.add_argument("source", help="github:owner/repo[@ref] or local:<path>")
    p_ov_add.add_argument("--workspace", required=True, help="Workspace directory containing git repos")
    p_ov_add.add_argument("--ref", help="Optional git ref/tag")
    p_ov_add.add_argument("--dev", action="store_true", help="Junction local overlay dir instead of copying")
    p_ov_add.add_argument("--dry-run", action="store_true")
    ov_sub.add_parser("list", help="List installed overlays")
    p_ov_sync = ov_sub.add_parser("sync", help="Re-scan registered workspaces and attach new repos")
    p_ov_sync.add_argument("name", nargs="?")
    p_ov_rm = ov_sub.add_parser("remove", help="Detach and remove an overlay")
    p_ov_rm.add_argument("name")

    p_sk = sub.add_parser("skills", help="Inspect active skills")
    sk_sub = p_sk.add_subparsers(dest="skills_cmd", required=True)
    sk_sub.add_parser("list", help="List active skills with source layer")

    p_per = sub.add_parser("personal", help="Manage vendor-neutral personal layer")
    per_sub = p_per.add_subparsers(dest="personal_cmd", required=True)
    p_adopt = per_sub.add_parser("adopt", help="Move a real personal skill dir into ~/.stratum/personal/skills/")
    p_adopt.add_argument("dir")

    p_mem = sub.add_parser("memory", help="Manage shared vendor-neutral Knowledge Base")
    mem_sub = p_mem.add_subparsers(dest="memory_cmd", required=True)
    p_mp = mem_sub.add_parser("path", help="Print canonical memory dir for a project")
    p_mp.add_argument("dir", nargs="?", default=".")
    p_mp.add_argument("--init", action="store_true")
    mem_sub.add_parser("list", help="List project memories sorted by most recently updated")
    p_ms = mem_sub.add_parser("search", help="Search all shared memory Markdown files")
    p_ms.add_argument("query")
    p_ml = mem_sub.add_parser("link", help="Bridge Claude Code project memory/ to shared memory")
    p_ml.add_argument("dir", nargs="?", default=".")
    p_mm = mem_sub.add_parser("migrate-claude", help="Safely migrate ~/.claude/projects/*/memory into ~/.stratum/memory/")
    p_mm.add_argument("--dry-run", action="store_true")
    p_mm.add_argument("--no-backup", action="store_true")
    p_mm.add_argument("--include-temp", action="store_true")

    p_up = sub.add_parser("upstream", help="Maintainer commands for skills.lock")
    up_sub = p_up.add_subparsers(dest="upstream_cmd", required=True)
    for cname in ("sync", "check", "outdated"):
        sp = up_sub.add_parser(cname)
        sp.add_argument("--root", default=".")
    sp_upd = up_sub.add_parser("update")
    sp_upd.add_argument("--root", default=".")
    sp_upd.add_argument("names", nargs="*")

    return parser


def main(argv: list[str] | None = None, *, home: Path | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args(argv)
    target_home = home if home is not None else Path.home()
    try:
        if args.cmd == "install":
            return _cmd_install(args, target_home)
        if args.cmd == "status":
            return _cmd_status(args, target_home)
        if args.cmd == "inspect":
            return _cmd_inspect(args, target_home)
        if args.cmd == "doctor":
            return _cmd_doctor(args, target_home)
        if args.cmd == "update":
            return _cmd_update(args, target_home)
        if args.cmd == "backup":
            return _cmd_backup(args, target_home)
        if args.cmd == "overlay":
            return _cmd_overlay(args, target_home)
        if args.cmd == "skills":
            return _cmd_skills(args, target_home)
        if args.cmd == "personal":
            return _cmd_personal(args, target_home)
        if args.cmd == "memory":
            return _cmd_memory(args, target_home)
        if args.cmd == "upstream":
            return _cmd_upstream(args)
        return 2
    except (OverlayError, SyncError, FileNotFoundError, FileExistsError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
