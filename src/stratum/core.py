"""Core materialization, personal layer, and WSL --share-with wiring."""

from __future__ import annotations

import shutil
from pathlib import Path

from stratum.fs import atomic_replace_dir, is_link, link_target, make_dir_link, remove_link, same_path
from stratum.state import stratum_dir

DEFAULT_PERSONAL_RULES = (
    "# Personal Rules\n\n"
    "<!-- Cross-agent personal preferences loaded by Claude Code, Antigravity, OpenCode, and Pi. -->\n"
    "<!-- Never overwritten by `stratum update`. -->\n"
)


def packaged_assets_dir() -> Path:
    return Path(__file__).resolve().parent / "assets"


def core_dir(home: Path) -> Path:
    return stratum_dir(home) / "core"


def personal_dir(home: Path) -> Path:
    return stratum_dir(home) / "personal"


def memory_dir(home: Path) -> Path:
    return stratum_dir(home) / "memory"


def overlays_dir(home: Path) -> Path:
    return stratum_dir(home) / "overlays"


def materialize_core(home: Path, dev_source: Path | None = None) -> Path:
    """Populate ~/.stratum/core from wheel assets or link to a local dev repo."""
    target = core_dir(home)
    target.parent.mkdir(parents=True, exist_ok=True)
    if dev_source is not None:
        src = (dev_source / "src" / "stratum" / "assets").resolve()
        if not src.is_dir():
            raise FileNotFoundError(f"dev source assets missing: {src}")
        if is_link(target):
            if same_path(link_target(target), src):
                return target
            remove_link(target)
        elif target.exists():
            shutil.rmtree(target)
        make_dir_link(src, target)
        return target

    src = packaged_assets_dir()
    if not src.is_dir():
        raise FileNotFoundError(f"packaged assets missing: {src}")
    atomic_replace_dir(target, src)
    return target


def setup_shared_home(home: Path, shared_stratum_dir: Path) -> list[str]:
    """Symlink ~/.stratum/{personal,memory} to a shared host directory (e.g. WSL -> /mnt/c/...)."""
    warnings: list[str] = []
    shared = shared_stratum_dir.resolve()
    if not shared.is_dir():
        raise FileNotFoundError(f"shared stratum directory not found: {shared}")
    local_root = stratum_dir(home)
    local_root.mkdir(parents=True, exist_ok=True)
    for sub in ("personal", "memory"):
        src = shared / sub
        src.mkdir(parents=True, exist_ok=True)
        dst = local_root / sub
        if is_link(dst):
            if same_path(link_target(dst), src):
                continue
            remove_link(dst)
        elif dst.exists():
            if any(dst.iterdir()):
                warnings.append(
                    f"{dst} is a non-empty local directory; not replaced with symlink to {src}. "
                    "Move its contents first, then re-run --share-with."
                )
                continue
            dst.rmdir()
        make_dir_link(src, dst)
    return warnings


def ensure_personal(home: Path) -> Path:
    """Create ~/.stratum/personal/{skills/,rules.md} without ever overwriting existing rules."""
    pdir = personal_dir(home)
    (pdir / "skills").mkdir(parents=True, exist_ok=True)
    rules = pdir / "rules.md"
    if not rules.exists():
        rules.write_text(DEFAULT_PERSONAL_RULES, encoding="utf-8", newline="\n")
    return pdir


def resolve_skill_sources(home: Path) -> dict[str, tuple[str, Path]]:
    """Return {skill_name: ('personal'|'core', path)} with personal overriding core."""
    resolved: dict[str, tuple[str, Path]] = {}
    core_skills = core_dir(home) / "skills"
    if core_skills.is_dir():
        for d in sorted(core_skills.iterdir()):
            if d.is_dir() and (d / "SKILL.md").is_file():
                resolved[d.name] = ("core", d)
    p_skills = personal_dir(home) / "skills"
    if p_skills.is_dir():
        for d in sorted(p_skills.iterdir()):
            if d.is_dir() and (d / "SKILL.md").is_file():
                resolved[d.name] = ("personal", d)
    return resolved


def adopt_personal_skill(home: Path, src: Path) -> tuple[str, Path]:
    """Move a real non-link personal skill directory into ~/.stratum/personal/skills/."""
    if is_link(src):
        raise ValueError(f"Refusing to adopt a symlink/junction: {src}")
    if not src.is_dir() or not (src / "SKILL.md").is_file():
        raise ValueError(f"Not a valid skill directory (missing SKILL.md): {src}")
    ensure_personal(home)
    dest = personal_dir(home) / "skills" / src.name
    if dest.exists() or is_link(dest):
        raise FileExistsError(f"Personal skill '{src.name}' already exists at {dest}")
    shutil.move(str(src), str(dest))
    return src.name, dest
