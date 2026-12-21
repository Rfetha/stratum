"""Vendor-neutral shared Knowledge Base (~/.stratum/memory/) and Claude Code bridge."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from stratum.core import memory_dir
from stratum.fs import is_link, link_target, make_dir_link, norm_key, remove_link, same_path, write_json_atomic

SCHEMA_VERSION = 1
_TEMP_MARKERS = (
    "appdata/local/temp",
    "appdata-local-temp",
    "scratch-workspaces",
    "windows/system32",
    "windows-system32",
    "/tmp/",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def index_path(home: Path) -> Path:
    return memory_dir(home) / "index.json"


def load_index(home: Path) -> dict:
    path = index_path(home)
    if not path.is_file():
        return {"schema_version": SCHEMA_VERSION, "projects": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data.get("projects"), dict):
            data["projects"] = {}
        return data
    except (OSError, json.JSONDecodeError):
        return {"schema_version": SCHEMA_VERSION, "projects": {}}


def save_index(home: Path, index: dict) -> None:
    index["schema_version"] = SCHEMA_VERSION
    write_json_atomic(index_path(home), index)


def normalize_remote(url: str) -> str:
    """Normalize SSH/HTTPS git remote URLs into a portable project slug."""
    u = url.strip().removesuffix("/").removesuffix(".git")
    m_ssh = re.match(r"^[^@]+@([^:]+):(.+)$", u)
    if m_ssh:
        host, path = m_ssh.group(1).lower(), m_ssh.group(2)
    else:
        m_http = re.match(r"^https?://(?:[^@/]+@)?([^/]+)/(.+)$", u)
        if not m_http:
            return re.sub(r"[^a-z0-9]+", "-", u.lower()).strip("-") or "repo"
        host, path = m_http.group(1).lower(), m_http.group(2)
    slug_path = re.sub(r"[^a-z0-9._-]+", "--", path.lower()).strip("-")
    if host == "github.com":
        return slug_path
    host_slug = re.sub(r"[^a-z0-9]+", "-", host).strip("-")
    return f"{host_slug}--{slug_path}"


def _git_origin(cwd: Path) -> str | None:
    if not cwd.is_dir():
        return None
    res = subprocess.run(
        ["git", "-C", str(cwd), "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        return None
    val = res.stdout.strip()
    return val or None


def _sanitize_slug(text: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", text.lower()).strip("-") or "project"


def resolve_project_slug(cwd: Path, index: dict) -> tuple[str, str | None]:
    """Resolve canonical slug for `cwd`, preferring existing path mappings for stability."""
    resolved = str(cwd.resolve())
    r_norm = norm_key(resolved)
    projects = index.get("projects") or {}

    # 1. Existing path match keeps slug stable even if `origin` remote is added later.
    for slug, meta in projects.items():
        for p in meta.get("paths") or []:
            if norm_key(p) == r_norm:
                return slug, _git_origin(cwd)

    # 2. Remote origin match shares memory across moves, worktrees, and Windows/WSL.
    origin = _git_origin(cwd)
    if origin:
        remote_slug = normalize_remote(origin)
        for slug, meta in projects.items():
            if any(normalize_remote(r) == remote_slug for r in (meta.get("remotes") or [])):
                return slug, origin
        return remote_slug, origin

    # 3. Non-git or remote-less fallback.
    digest = hashlib.sha256(r_norm.encode("utf-8")).hexdigest()[:8]
    return f"{_sanitize_slug(cwd.name)}-{digest}", None


def _touch_project_entry(
    index: dict,
    slug: str,
    *,
    path_str: str | None = None,
    remote: str | None = None,
    claude_key: str | None = None,
) -> None:
    projects = index.setdefault("projects", {})
    meta = projects.setdefault(slug, {"remotes": [], "paths": [], "claude_keys": [], "updated_at": _now_iso()})
    if path_str and not any(norm_key(p) == norm_key(path_str) for p in meta["paths"]):
        meta["paths"].append(path_str)
    if remote:
        norm_r = normalize_remote(remote)
        if not any(normalize_remote(r) == norm_r for r in meta["remotes"]):
            meta["remotes"].append(remote)
    if claude_key and claude_key not in meta["claude_keys"]:
        meta["claude_keys"].append(claude_key)
    meta["updated_at"] = _now_iso()


def get_memory_path(home: Path, cwd: Path, *, init: bool = False) -> Path:
    """Return canonical shared memory directory for `cwd` (creating & indexing if init=True)."""
    index = load_index(home)
    slug, origin = resolve_project_slug(cwd, index)
    proj_dir = memory_dir(home) / "projects" / slug
    if init:
        global_dir = memory_dir(home) / "global"
        global_dir.mkdir(parents=True, exist_ok=True)
        global_mem = global_dir / "MEMORY.md"
        if not global_mem.exists():
            global_mem.write_text("# Global Memory\n", encoding="utf-8", newline="\n")
        proj_dir.mkdir(parents=True, exist_ok=True)
        proj_mem = proj_dir / "MEMORY.md"
        if not proj_mem.exists():
            proj_mem.write_text(f"# Project Memory ({slug})\n", encoding="utf-8", newline="\n")
        _touch_project_entry(index, slug, path_str=str(cwd.resolve()), remote=origin)
        save_index(home, index)
    return proj_dir


@dataclass
class MemorySummary:
    slug: str
    path: str
    md_count: int
    last_modified: float
    claude_linked: bool
    remotes: list[str] = field(default_factory=list)
    paths: list[str] = field(default_factory=list)


def _dir_md_stats(directory: Path) -> tuple[int, float]:
    if not directory.is_dir():
        return 0, 0.0
    mds = [p for p in directory.rglob("*.md") if p.is_file()]
    if not mds:
        return 0, 0.0
    latest = max(p.stat().st_mtime for p in mds)
    return len(mds), latest


def _linked_claude_targets(home: Path) -> set[str]:
    targets: set[str] = set()
    cproj = home / ".claude" / "projects"
    if not cproj.is_dir():
        return targets
    for d in cproj.iterdir():
        mem = d / "memory"
        if is_link(mem):
            targets.add(norm_key(link_target(mem)))
    return targets


def list_memories(home: Path) -> list[MemorySummary]:
    """List global + all project memory dirs sorted by most recently updated descending."""
    index = load_index(home)
    projects_meta = index.get("projects") or {}
    linked_targets = _linked_claude_targets(home)
    results: list[MemorySummary] = []

    global_dir = memory_dir(home) / "global"
    if global_dir.is_dir():
        cnt, mtime = _dir_md_stats(global_dir)
        results.append(MemorySummary("global", str(global_dir), cnt, mtime, False))

    p_root = memory_dir(home) / "projects"
    if p_root.is_dir():
        for d in p_root.iterdir():
            if not d.is_dir():
                continue
            cnt, mtime = _dir_md_stats(d)
            meta = projects_meta.get(d.name) or {}
            results.append(
                MemorySummary(
                    slug=d.name,
                    path=str(d),
                    md_count=cnt,
                    last_modified=mtime,
                    claude_linked=norm_key(d) in linked_targets,
                    remotes=list(meta.get("remotes") or []),
                    paths=list(meta.get("paths") or []),
                )
            )
    results.sort(key=lambda s: (-s.last_modified, s.slug))
    return results


@dataclass(frozen=True)
class SearchHit:
    slug: str
    rel_file: str
    line_no: int
    line_text: str


def search_memories(home: Path, query: str) -> list[SearchHit]:
    """Case-insensitive substring search across all Markdown files in ~/.stratum/memory/."""
    needle = query.strip().lower()
    if not needle:
        return []
    mroot = memory_dir(home)
    if not mroot.is_dir():
        return []
    hits: list[SearchHit] = []
    for md in sorted(mroot.rglob("*.md")):
        if not md.is_file():
            continue
        rel = md.relative_to(mroot).as_posix()
        parts = rel.split("/")
        slug = parts[1] if len(parts) >= 3 and parts[0] == "projects" else parts[0]
        try:
            text = md.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if needle in line.lower():
                hits.append(SearchHit(slug, rel, lineno, line.strip()))
    return hits


def encode_claude_key(path_str: str) -> str:
    return re.sub(r"[^A-Za-z0-9-]", "-", path_str)


def find_or_build_claude_project_dir(claude_projects_dir: Path, path_str: str) -> Path:
    encoded = encode_claude_key(path_str)
    if claude_projects_dir.is_dir():
        enc_low = encoded.lower()
        for child in claude_projects_dir.iterdir():
            if child.is_dir() and child.name.lower() == enc_low:
                return child
    return claude_projects_dir / encoded


def _recover_cwd_from_sessions(project_dir: Path) -> str | None:
    for jsonl in sorted(project_dir.glob("*.jsonl")):
        try:
            with jsonl.open("r", encoding="utf-8", errors="replace") as fh:
                for idx, line in enumerate(fh):
                    if idx >= 40:
                        break
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    cwd = obj.get("cwd")
                    if isinstance(cwd, str) and cwd.strip():
                        return cwd.strip()
        except OSError:
            continue
    return None


def _is_temp_or_system_dir(path_str: str) -> bool:
    low = path_str.replace("\\", "/").lower()
    return any(marker in low for marker in _TEMP_MARKERS)


def _files_snapshot(directory: Path) -> tuple[int, int]:
    files = [p for p in directory.rglob("*") if p.is_file()]
    return len(files), sum(p.stat().st_size for p in files)


def _copy_merge_file(src: Path, dst_dir: Path, conflict_tag: str, dst_name: str | None = None) -> tuple[str, bool]:
    """Copy `src` into `dst_dir`; returns (dest_filename, had_conflict)."""
    target_name = dst_name or src.name
    dst = dst_dir / target_name
    if dst.exists():
        if dst.read_bytes() == src.read_bytes():
            return target_name, False
        stem = Path(target_name).stem
        suffix = Path(target_name).suffix
        conflict_name = f"{stem}.conflict-{conflict_tag}{suffix}"
        shutil.copy2(src, dst_dir / conflict_name)
        return conflict_name, True
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return target_name, False


@dataclass
class MigrationAction:
    claude_key: str
    recovered_cwd: str | None
    slug: str
    file_count: int
    has_sibling_memory: bool
    conflicts: int = 0
    status: str = "planned"  # "planned" | "migrated" | "skipped"
    reason: str = ""


@dataclass
class MigrationReport:
    dry_run: bool
    actions: list[MigrationAction] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def conflict_count(self) -> int:
        return sum(a.conflicts for a in self.actions)


def _is_already_linked_to_stratum(mem_path: Path, home: Path) -> bool:
    if not is_link(mem_path):
        return False
    mroot = norm_key(memory_dir(home)).rstrip("\\/")
    t = norm_key(link_target(mem_path))
    return t.startswith(mroot + os.sep) or t.startswith(mroot + "/")


def _plan_claude_project(project_dir: Path, home: Path, index: dict, include_temp: bool) -> MigrationAction:
    key = project_dir.name
    recovered = _recover_cwd_from_sessions(project_dir)
    check_str = recovered or key
    if not include_temp and _is_temp_or_system_dir(check_str):
        return MigrationAction(key, recovered, "", 0, False, status="skipped", reason="temp/system")

    mem_sub = project_dir / "memory"
    if _is_already_linked_to_stratum(mem_sub, home):
        return MigrationAction(key, recovered, "", 0, False, status="skipped", reason="already linked")

    has_sub_files = mem_sub.is_dir() and not is_link(mem_sub) and any(mem_sub.rglob("*.md"))
    sibling = project_dir / "MEMORY.md"
    has_sibling = sibling.is_file()
    if not has_sub_files and not has_sibling:
        return MigrationAction(key, recovered, "", 0, False, status="skipped", reason="empty")

    file_count = len([p for p in mem_sub.rglob("*") if p.is_file()]) if has_sub_files else 0
    if has_sibling:
        file_count += 1

    if recovered and Path(recovered).is_dir():
        slug, _ = resolve_project_slug(Path(recovered), index)
    else:
        # Check if an existing index entry tracks this claude_key
        slug = ""
        for s, meta in (index.get("projects") or {}).items():
            if key in (meta.get("claude_keys") or []):
                slug = s
                break
        if not slug:
            slug = _sanitize_slug(key)

    return MigrationAction(key, recovered, slug, file_count, has_sibling, status="planned")


def count_unmigrated_claude_memories(home: Path) -> int:
    cproj = home / ".claude" / "projects"
    if not cproj.is_dir():
        return 0
    index = load_index(home)
    count = 0
    for d in cproj.iterdir():
        if not d.is_dir():
            continue
        act = _plan_claude_project(d, home, index, include_temp=False)
        if act.status == "planned":
            count += 1
    return count


def link_claude_memory(home: Path, cwd: Path) -> tuple[Path, Path]:
    """Ensure ~/.claude/projects/<key>/memory points to canonical ~/.stratum/memory/projects/<slug>/."""
    canon = get_memory_path(home, cwd, init=True)
    index = load_index(home)
    slug = canon.name
    cproj_root = home / ".claude" / "projects"
    cproj = find_or_build_claude_project_dir(cproj_root, str(cwd.resolve()))
    cproj.mkdir(parents=True, exist_ok=True)
    mem_sub = cproj / "memory"

    if is_link(mem_sub):
        if same_path(link_target(mem_sub), canon):
            _touch_project_entry(index, slug, claude_key=cproj.name)
            save_index(home, index)
            return mem_sub, canon
        remove_link(mem_sub)
    elif mem_sub.is_dir():
        tag = hashlib.sha256(cproj.name.encode("utf-8")).hexdigest()[:8]
        for f in sorted(mem_sub.rglob("*")):
            if f.is_file():
                rel_parent = f.parent.relative_to(mem_sub)
                dst_dir = canon / rel_parent
                dst_dir.mkdir(parents=True, exist_ok=True)
                _copy_merge_file(f, dst_dir, tag)
        bak = cproj / f"memory.bak-{_timestamp()}"
        mem_sub.rename(bak)

    make_dir_link(canon, mem_sub)
    _touch_project_entry(index, slug, path_str=str(cwd.resolve()), claude_key=cproj.name)
    save_index(home, index)
    return mem_sub, canon


def migrate_claude_memories(
    home: Path,
    *,
    dry_run: bool = False,
    keep_backup: bool = True,
    include_temp: bool = False,
) -> MigrationReport:
    """Safely migrate all non-empty Claude project memories into ~/.stratum/memory/."""
    report = MigrationReport(dry_run=dry_run)
    cproj_root = home / ".claude" / "projects"
    if not cproj_root.is_dir():
        return report

    index = load_index(home)
    ts = _timestamp()
    for d in sorted(cproj_root.iterdir()):
        if not d.is_dir():
            continue
        action = _plan_claude_project(d, home, index, include_temp=include_temp)
        report.actions.append(action)
        if action.status != "planned":
            continue
        if dry_run:
            # Preview conflict count without modifying anything
            canon = memory_dir(home) / "projects" / action.slug
            mem_sub = d / "memory"
            if mem_sub.is_dir() and not is_link(mem_sub):
                for f in mem_sub.rglob("*"):
                    if f.is_file():
                        target = canon / f.relative_to(mem_sub)
                        if target.exists() and target.read_bytes() != f.read_bytes():
                            action.conflicts += 1
            if action.has_sibling_memory:
                sib_t = canon / "MEMORY.top-level.md"
                if sib_t.exists() and sib_t.read_bytes() != (d / "MEMORY.md").read_bytes():
                    action.conflicts += 1
            continue

        try:
            canon = memory_dir(home) / "projects" / action.slug
            canon.mkdir(parents=True, exist_ok=True)
            tag = hashlib.sha256(d.name.encode("utf-8")).hexdigest()[:8]
            mem_sub = d / "memory"
            copied_files = 0
            if mem_sub.is_dir() and not is_link(mem_sub):
                src_count, src_bytes = _files_snapshot(mem_sub)
                for f in sorted(mem_sub.rglob("*")):
                    if not f.is_file():
                        continue
                    dst_sub = canon / f.parent.relative_to(mem_sub)
                    dst_sub.mkdir(parents=True, exist_ok=True)
                    _, conflict = _copy_merge_file(f, dst_sub, tag)
                    if conflict:
                        action.conflicts += 1
                    copied_files += 1
                if copied_files != src_count:
                    raise OSError(f"Copy count mismatch for {d.name}: {copied_files} != {src_count}")
                bak = d / f"memory.bak-{ts}"
                mem_sub.rename(bak)
                make_dir_link(canon, mem_sub)
                if not keep_backup and bak.exists():
                    shutil.rmtree(bak, ignore_errors=True)
            elif not is_link(mem_sub):
                make_dir_link(canon, mem_sub)

            if action.has_sibling_memory:
                _, conflict = _copy_merge_file(d / "MEMORY.md", canon, tag, dst_name="MEMORY.top-level.md")
                if conflict:
                    action.conflicts += 1

            origin = _git_origin(Path(action.recovered_cwd)) if action.recovered_cwd else None
            _touch_project_entry(
                index,
                action.slug,
                path_str=action.recovered_cwd,
                remote=origin,
                claude_key=d.name,
            )
            action.status = "migrated"
        except OSError as exc:
            report.errors.append(f"{d.name}: {exc}")
            action.status = "skipped"
            action.reason = str(exc)

    if not dry_run:
        save_index(home, index)
    return report
