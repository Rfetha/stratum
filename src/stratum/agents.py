"""4-agent (Claude Code, Antigravity, OpenCode, Pi) global & repo-local wiring, inspect, and doctor."""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from stratum.core import core_dir, overlays_dir, personal_dir, resolve_skill_sources
from stratum.fs import (
    is_link,
    is_onedrive_path,
    link_target,
    make_dir_link,
    norm_key,
    remove_link,
    same_path,
    upsert_managed_block,
    write_json_atomic,
)
from stratum.state import load_state, stratum_dir

CORE_BEGIN = "<!-- stratum:core:begin -->"
CORE_END = "<!-- stratum:core:end -->"
ANTIGRAVITY_RULE_LIMIT = 24_000


def _posix_abs(path: Path) -> str:
    return path.resolve().as_posix()


def _tilde_path(path: Path, home: Path) -> str:
    try:
        rel = path.resolve().relative_to(home.resolve())
        return "~/" + rel.as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _is_under_any(target: Path, parents: list[Path]) -> bool:
    t = norm_key(target)
    for parent in parents:
        p = norm_key(parent).rstrip("\\/")
        if t.startswith(p + os.sep) or t.startswith(p + "/"):
            return True
    return False


def _sync_skill_dir_links(
    dest: Path,
    sources: dict[str, tuple[str, Path]],
    managed_parents: list[Path],
    *,
    replace_links: bool,
) -> list[str]:
    warnings: list[str] = []
    dest.mkdir(parents=True, exist_ok=True)
    expected = {name: path for name, (_, path) in sources.items()}

    # Clean stale links that belonged to stratum core/personal.
    for entry in sorted(dest.iterdir()):
        if entry.name in expected:
            continue
        if is_link(entry) and _is_under_any(link_target(entry), managed_parents):
            remove_link(entry)

    for name, target in sorted(expected.items()):
        link = dest / name
        if is_link(link):
            cur_target = link_target(link)
            if same_path(cur_target, target):
                continue
            dangling = not link.exists()
            ours = _is_under_any(cur_target, managed_parents)
            if ours or dangling or replace_links:
                remove_link(link)
                make_dir_link(target, link)
            else:
                warnings.append(
                    f"{link} points elsewhere ({cur_target}); re-run with --replace-links to take over"
                )
        elif link.exists():
            warnings.append(f"{link} is a real personal directory; skill '{name}' not linked")
        else:
            make_dir_link(target, link)
    return warnings


def _render_pi_core_block(home: Path) -> str:
    # Why: Pi does not expand @-import lines, so core + methodology + personal rules are inlined.
    parts: list[str] = []
    cdir = core_dir(home)
    agents_md = cdir / "AGENTS.md"
    if agents_md.is_file():
        parts.append(agents_md.read_text(encoding="utf-8").strip())
    method_md = cdir / "docs" / "kodlama-metodolojisi.md"
    if method_md.is_file():
        parts.append(method_md.read_text(encoding="utf-8").strip())
    p_rules = personal_dir(home) / "rules.md"
    if p_rules.is_file():
        non_comment = [
            line for line in p_rules.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("<!--") and line.strip() != "# Personal Rules"
        ]
        if non_comment:
            parts.append(p_rules.read_text(encoding="utf-8").strip())
    return "\n\n---\n\n".join(parts)


def _wire_claude_global(home: Path) -> list[str]:
    warnings: list[str] = []
    c_agents = _tilde_path(core_dir(home) / "AGENTS.md", home)
    c_method = _tilde_path(core_dir(home) / "docs" / "kodlama-metodolojisi.md", home)
    p_rules = _tilde_path(personal_dir(home) / "rules.md", home)
    body = f"@{c_agents}\n@{c_method}\n@{p_rules}"
    claude_md = home / ".claude" / "CLAUDE.md"
    _, outside = upsert_managed_block(claude_md, CORE_BEGIN, CORE_END, body)
    for line in outside.splitlines():
        s = line.strip()
        if not s.startswith("@"):
            continue
        ref = s[1:].strip()
        resolved = home / ref[2:] if ref.startswith("~/") else Path(ref)
        if not resolved.exists() or "kodlama-metodolojisi.md" in ref:
            warnings.append(f"{claude_md}: stale or duplicate @import '{s}'")
    return warnings


def _wire_antigravity_global(home: Path) -> list[str]:
    warnings: list[str] = []
    c_agents = _posix_abs(core_dir(home) / "AGENTS.md")
    c_method = _posix_abs(core_dir(home) / "docs" / "kodlama-metodolojisi.md")
    p_rules = _posix_abs(personal_dir(home) / "rules.md")
    body = f"@[stratum-core]({c_agents})\n@[stratum-methodology]({c_method})\n@[stratum-personal]({p_rules})"
    gem_dir = home / ".gemini" / "config"
    gem_agents = gem_dir / "AGENTS.md"
    upsert_managed_block(gem_agents, CORE_BEGIN, CORE_END, body)

    expanded_size = 0
    for f in (
        core_dir(home) / "AGENTS.md",
        core_dir(home) / "docs" / "kodlama-metodolojisi.md",
        personal_dir(home) / "rules.md",
    ):
        if f.is_file():
            expanded_size += len(f.read_bytes())
    if expanded_size > ANTIGRAVITY_RULE_LIMIT:
        warnings.append(
            f"{gem_agents}: expanded rules ({expanded_size}B) exceed Antigravity's 24 KB limit"
        )

    skills_json = gem_dir / "skills.json"
    data = json.loads(skills_json.read_text(encoding="utf-8")) if skills_json.is_file() else {}
    entries = data.get("entries") or []
    claude_skills = norm_key(home / ".claude" / "skills")
    agents_skills = norm_key(home / ".agents" / "skills")
    has_skills_entry = any(
        norm_key(Path(e.get("path", ""))) in {claude_skills, agents_skills}
        for e in entries
        if isinstance(e, dict) and e.get("path")
    )
    if not has_skills_entry:
        entries.append({"path": _posix_abs(home / ".agents" / "skills")})
        data["entries"] = entries
        write_json_atomic(skills_json, data)
    return warnings


def _wire_opencode_global(home: Path) -> list[str]:
    oc_path = home / ".config" / "opencode" / "opencode.json"
    data = json.loads(oc_path.read_text(encoding="utf-8")) if oc_path.is_file() else {
        "$schema": "https://opencode.ai/config.json"
    }
    stratum_prefix = norm_key(stratum_dir(home)).rstrip("\\/")
    existing = [
        p for p in (data.get("instructions") or [])
        if isinstance(p, str)
        and not norm_key(p).startswith(stratum_prefix + os.sep)
        and not norm_key(p).startswith(stratum_prefix + "/")
    ]
    wanted = [
        _posix_abs(core_dir(home) / "AGENTS.md"),
        _posix_abs(core_dir(home) / "docs" / "kodlama-metodolojisi.md"),
        _posix_abs(personal_dir(home) / "rules.md"),
    ]
    merged = existing + [w for w in wanted if w not in existing]
    if data.get("instructions") != merged:
        data["instructions"] = merged
        write_json_atomic(oc_path, data)
    return []


def _wire_pi_global(home: Path, *, with_pi_extensions: bool) -> list[str]:
    pi_dir = home / ".pi" / "agent"
    pi_md = pi_dir / "AGENTS.md"
    upsert_managed_block(pi_md, CORE_BEGIN, CORE_END, _render_pi_core_block(home))
    if with_pi_extensions:
        src_root = core_dir(home) / "pi"
        for sub in ("agents", "extensions"):
            src = src_root / sub
            if not src.is_dir():
                continue
            for item in src.rglob("*"):
                if not item.is_file():
                    continue
                rel = item.relative_to(src)
                dst = pi_dir / sub / rel
                if not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, dst)
    return []


def wire_global_agents(
    home: Path,
    *,
    replace_links: bool = False,
    with_pi_extensions: bool = False,
) -> list[str]:
    """Wire core + personal rules and skills globally for all 4 agents."""
    warnings: list[str] = []
    sources = resolve_skill_sources(home)
    managed_parents = [core_dir(home) / "skills", personal_dir(home) / "skills"]

    skill_targets = [home / ".claude" / "skills", home / ".agents" / "skills"]
    pi_skills = home / ".pi" / "agent" / "skills"
    if pi_skills.is_dir():
        skill_targets.append(pi_skills)
    for target in skill_targets:
        warnings += _sync_skill_dir_links(target, sources, managed_parents, replace_links=replace_links)

    warnings += _wire_claude_global(home)
    warnings += _wire_antigravity_global(home)
    warnings += _wire_opencode_global(home)
    warnings += _wire_pi_global(home, with_pi_extensions=with_pi_extensions)
    return warnings


@dataclass
class DoctorReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    info: list[str] = field(default_factory=list)

    @property
    def is_clean(self) -> bool:
        return not self.errors and not self.warnings


def _find_plugin_skill_collisions(home: Path, active_skills: set[str]) -> list[str]:
    warnings: list[str] = []
    # Antigravity plugins under ~/.gemini/config/plugins/<plugin>/skills/<skill>
    gem_plugins = home / ".gemini" / "config" / "plugins"
    gem_cfg_path = home / ".gemini" / "config" / "config.json"
    disabled_gem: set[str] = set()
    if gem_cfg_path.is_file():
        try:
            gcfg = json.loads(gem_cfg_path.read_text(encoding="utf-8"))
            for name, meta in (gcfg.get("plugins") or {}).items():
                if isinstance(meta, dict) and meta.get("enabled") is False:
                    disabled_gem.add(name)
        except (OSError, json.JSONDecodeError):
            pass
    if gem_plugins.is_dir():
        for plugin in sorted(gem_plugins.iterdir()):
            if not plugin.is_dir() or plugin.name in disabled_gem:
                continue
            p_skills = plugin / "skills"
            if not p_skills.is_dir():
                continue
            overlap = sorted(d.name for d in p_skills.iterdir() if d.is_dir() and d.name in active_skills)
            if overlap:
                sample = ", ".join(overlap[:5]) + ("..." if len(overlap) > 5 else "")
                warnings.append(
                    f"Antigravity plugin '{plugin.name}' overlaps with stratum skills ({sample})"
                )

    # Claude Code enabledPlugins colliding with stratum skill names
    claude_settings = home / ".claude" / "settings.json"
    claude_plugins_dir = home / ".claude" / "plugins"
    if claude_settings.is_file() and claude_plugins_dir.is_dir():
        try:
            settings = json.loads(claude_settings.read_text(encoding="utf-8"))
            enabled = [k for k, v in (settings.get("enabledPlugins") or {}).items() if v is True]
        except (OSError, json.JSONDecodeError):
            enabled = []
        for plugin_id in enabled:
            short = plugin_id.split("@", 1)[0]
            if short in active_skills:
                warnings.append(f"Claude enabledPlugin '{plugin_id}' may overlap with stratum skill '{short}'")
    return warnings


def run_doctor(home: Path) -> DoctorReport:
    """Run generic health checks across all 4 layers and 4 agents (no hardcoded company names)."""
    report = DoctorReport()
    state = load_state(home)
    cdir = core_dir(home)
    if not (cdir / "AGENTS.md").is_file():
        report.errors.append(f"Core missing: {cdir / 'AGENTS.md'} (run `stratum install`)")
        return report

    # Collect active skill names (core + personal + overlays)
    active_skills = set(resolve_skill_sources(home).keys())
    for ov_name in state.overlays:
        ov_skills = overlays_dir(home) / ov_name / "skills"
        if ov_skills.is_dir():
            active_skills |= {d.name for d in ov_skills.iterdir() if d.is_dir()}

    # Check global rule files for markers
    for label, path in (
        ("Claude", home / ".claude" / "CLAUDE.md"),
        ("Antigravity", home / ".gemini" / "config" / "AGENTS.md"),
        ("Pi", home / ".pi" / "agent" / "AGENTS.md"),
    ):
        if not path.is_file() or CORE_BEGIN not in path.read_text(encoding="utf-8"):
            report.warnings.append(f"{label} global rule file missing stratum block: {path}")

    oc_path = home / ".config" / "opencode" / "opencode.json"
    if not oc_path.is_file():
        report.warnings.append(f"OpenCode global config missing: {oc_path}")
    else:
        try:
            oc = json.loads(oc_path.read_text(encoding="utf-8"))
            instr = oc.get("instructions") or []
            if not any(norm_key(str(cdir)) in norm_key(p) for p in instr if isinstance(p, str)):
                report.warnings.append(f"OpenCode instructions missing stratum core: {oc_path}")
        except (OSError, json.JSONDecodeError) as exc:
            report.errors.append(f"OpenCode config unreadable: {oc_path}: {exc}")

    # Check broken links in global skill dirs
    for sdir in (home / ".claude" / "skills", home / ".agents" / "skills"):
        if not sdir.is_dir():
            report.warnings.append(f"Global skill dir missing: {sdir}")
            continue
        for entry in sorted(sdir.iterdir()):
            if is_link(entry) and not entry.exists():
                report.warnings.append(f"Broken link: {entry} -> {link_target(entry)}")

    # Stale @import lines in ~/.claude/CLAUDE.md outside stratum block
    claude_md = home / ".claude" / "CLAUDE.md"
    if claude_md.is_file():
        text = claude_md.read_text(encoding="utf-8")
        start, stop = text.find(CORE_BEGIN), text.find(CORE_END)
        outside = text[:start] + text[stop + len(CORE_END):] if start != -1 and stop != -1 else text
        for line in outside.splitlines():
            s = line.strip()
            if s.startswith("@"):
                ref = s[1:].strip()
                resolved = home / ref[2:] if ref.startswith("~/") else Path(ref)
                if not resolved.exists() or "kodlama-metodolojisi.md" in ref:
                    report.warnings.append(f"Stale or duplicate @import in {claude_md}: {s}")

    # Dynamic plugin collision detection
    report.warnings += _find_plugin_skill_collisions(home, active_skills)

    # Check overlay workspaces (OneDrive note + missing repos)
    for ov_name, ov in state.overlays.items():
        for ws in ov.workspaces:
            if is_onedrive_path(Path(ws)):
                report.info.append(
                    f"Overlay '{ov_name}' workspace is inside OneDrive ({ws}); "
                    "using managed copies for repo-local skills."
                )
        for rec in ov.attached_repos.values():
            rpath = Path(rec.path)
            if not rpath.is_dir():
                report.warnings.append(f"Attached repo no longer exists ({ov_name}): {rpath}")

    # Unmigrated Claude memory directories
    from stratum.memory import count_unmigrated_claude_memories

    unmigrated = count_unmigrated_claude_memories(home)
    if unmigrated:
        report.info.append(
            f"{unmigrated} unmigrated Claude project memory folder(s) found; "
            "run `stratum memory migrate-claude --dry-run`."
        )

    return report


def inspect_directory(home: Path, target_dir: Path) -> dict:
    """Inspect a project directory: active overlay, rules, skills, memory, MCP."""
    from stratum.memory import get_memory_path

    resolved = target_dir.resolve()
    state = load_state(home)
    active_overlay: str | None = None
    attach_rec = None
    for name, ov in state.overlays.items():
        if norm_key(resolved) in ov.attached_repos:
            active_overlay = name
            attach_rec = ov.attached_repos[norm_key(resolved)]
            break

    skill_sources = resolve_skill_sources(home)
    overlay_skills: list[str] = []
    if active_overlay:
        ov_sdir = overlays_dir(home) / active_overlay / "skills"
        if ov_sdir.is_dir():
            overlay_skills = sorted(d.name for d in ov_sdir.iterdir() if d.is_dir())

    mem_path = get_memory_path(home, resolved, init=False)
    mem_files = sorted(p.name for p in mem_path.glob("*.md")) if mem_path.is_dir() else []

    rules = {
        "claude": [str(home / ".claude" / "CLAUDE.md")]
        + ([str(resolved / "CLAUDE.local.md")] if (resolved / "CLAUDE.local.md").is_file() else [])
        + ([str(resolved / "CLAUDE.md")] if (resolved / "CLAUDE.md").is_file() else []),
        "antigravity": [str(home / ".gemini" / "config" / "AGENTS.md")]
        + (
            [str(p) for p in sorted((resolved / ".agents" / "rules").glob("*.md"))]
            if (resolved / ".agents" / "rules").is_dir()
            else []
        ),
        "opencode": [str(home / ".config" / "opencode" / "opencode.json")]
        + ([str(resolved / "opencode.json")] if (resolved / "opencode.json").is_file() else []),
        "pi": [str(home / ".pi" / "agent" / "AGENTS.md")]
        + ([str(resolved / "AGENTS.md")] if (resolved / "AGENTS.md").is_file() else []),
    }

    mcp_status = "none"
    if (resolved / ".mcp.json").is_file():
        if attach_rec and ".mcp.json" in attach_rec.managed_files:
            mcp_status = "managed by overlay"
        else:
            mcp_status = "repo-owned (.mcp.json)"

    return {
        "directory": str(resolved),
        "onedrive": is_onedrive_path(resolved),
        "overlay": active_overlay,
        "skill_mode": attach_rec.skill_mode if attach_rec else None,
        "core_skill_count": sum(1 for src, _ in skill_sources.values() if src == "core"),
        "personal_skill_count": sum(1 for src, _ in skill_sources.values() if src == "personal"),
        "overlay_skills": overlay_skills,
        "rules": rules,
        "mcp_status": mcp_status,
        "memory_path": str(mem_path),
        "memory_files": mem_files,
    }
