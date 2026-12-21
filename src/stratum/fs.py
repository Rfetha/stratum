"""Cross-platform filesystem, junction/symlink, atomic write, and git-exclude helpers."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


def is_link(path: Path) -> bool:
    """Return True for POSIX symlinks and Windows junctions/symlinks (including dangling)."""
    return os.path.islink(path) or os.path.isjunction(path)


def link_target(link: Path) -> Path:
    """Return raw target path of a symlink/junction with Windows extended-length prefixes stripped."""
    raw = os.readlink(link)
    for prefix in ("\\\\?\\", "\\??\\"):
        if raw.startswith(prefix):
            raw = raw[len(prefix):]
            break
    return Path(raw)


def same_path(a: Path, b: Path) -> bool:
    """Compare two paths with platform case-folding and normalization."""
    return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def norm_key(path: Path | str) -> str:
    """Canonical dictionary key for filesystem paths."""
    return os.path.normcase(os.path.normpath(str(path)))


def is_onedrive_path(path: Path) -> bool:
    """Return True if path resides inside a OneDrive synced folder."""
    raw_norm = os.path.normcase(os.path.normpath(str(path)))
    for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        val = os.environ.get(var)
        if not val:
            continue
        env_norm = os.path.normcase(os.path.normpath(val)).rstrip("\\/")
        if raw_norm == env_norm or raw_norm.startswith(env_norm + os.sep) or raw_norm.startswith(env_norm + "/"):
            return True
    parts = [p.lower() for p in raw_norm.replace("\\", "/").split("/") if p]
    return "onedrive" in parts


def _assert_no_cycle(target: Path, link: Path) -> None:
    # Why: linking a directory to itself, an ancestor, or a descendant creates recursive scans.
    t = os.path.normcase(os.path.abspath(str(target)))
    l = os.path.normcase(os.path.abspath(str(link)))
    if t == l:
        raise ValueError(f"Cycle detected: cannot link {link} to itself")
    sep = os.sep
    if l.startswith(t.rstrip("\\/") + sep) or t.startswith(l.rstrip("\\/") + sep):
        raise ValueError(f"Cycle detected: cannot link {link} <-> {target}")


def make_dir_link(target: Path, link: Path) -> None:
    """Create a directory junction (Windows, no admin needed) or symlink (POSIX)."""
    _assert_no_cycle(target, link)
    link.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def remove_link(link: Path) -> None:
    """Remove only the junction/symlink itself; never touches the target directory."""
    if not is_link(link):
        raise ValueError(f"Refusing remove_link on non-link path: {link}")
    if sys.platform == "win32":
        os.rmdir(link)
    else:
        link.unlink()


def atomic_replace_dir(target: Path, rendered: Path) -> None:
    """Replace `target` with a copy of `rendered`, keeping the old tree until copy succeeds."""
    if is_link(target):
        remove_link(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    old = target.with_name(target.name + ".old")
    if old.exists():
        shutil.rmtree(old)
    try:
        if target.exists():
            target.rename(old)
        shutil.copytree(rendered, target)
    except OSError as exc:
        if old.exists():
            if target.exists():
                shutil.rmtree(target, ignore_errors=True)
            old.rename(target)
        raise OSError(f"Failed to replace {target}: {exc}") from exc
    if old.exists():
        shutil.rmtree(old, ignore_errors=True)


def write_json_atomic(path: Path, data: Any, *, retries: int = 3, delay: float = 0.1) -> None:
    """Atomically write JSON with short retries for Windows/WSL 9P transient locks."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    tmp.write_text(payload, encoding="utf-8", newline="\n")
    last_exc: OSError | None = None
    for attempt in range(retries):
        try:
            os.replace(tmp, path)
            return
        except OSError as exc:
            last_exc = exc
            if attempt + 1 < retries:
                time.sleep(delay)
    if tmp.exists():
        tmp.unlink(missing_ok=True)
    raise OSError(f"Failed to write {path}: {last_exc}") from last_exc


def upsert_managed_block(path: Path, begin: str, end: str, body: str) -> tuple[bool, str]:
    """Insert or replace a marker-delimited block while preserving surrounding text.

    Returns (changed, outside_text).
    """
    block = f"{begin}\n{body.rstrip()}\n{end}\n"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    start = text.find(begin)
    stop = text.find(end)
    if start != -1 and stop != -1 and stop >= start:
        after = text[stop + len(end):].removeprefix("\n")
        outside = text[:start] + after
        updated = text[:start] + block + after
    else:
        outside = text
        sep = ""
        if text:
            sep = "\n" if text.endswith("\n") else "\n\n"
            if text.endswith("\n") and not text.endswith("\n\n"):
                sep = "\n"
        updated = text + sep + block
    changed = updated != text
    if changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(updated, encoding="utf-8", newline="\n")
    return changed, outside


def remove_managed_block(path: Path, begin: str, end: str) -> bool:
    """Remove a marker-delimited block; deletes the file if nothing remains."""
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    start = text.find(begin)
    stop = text.find(end)
    if start == -1 or stop == -1 or stop < start:
        return False
    before = text[:start].rstrip("\r\n")
    after = text[stop + len(end):].lstrip("\r\n")
    if before and after:
        remaining = before + "\n\n" + after
    elif before:
        remaining = before + "\n"
    elif after:
        remaining = after
    else:
        remaining = ""
    if remaining:
        path.write_text(remaining, encoding="utf-8", newline="\n")
    else:
        path.unlink()
    return True


def git_common_dir(repo: Path) -> Path | None:
    """Resolve the shared .git common directory for a repo or worktree."""
    res = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--git-common-dir"],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        return None
    raw = res.stdout.strip()
    if not raw:
        return None
    p = Path(raw)
    return p if p.is_absolute() else (repo / p).resolve()


def git_is_tracked(repo: Path, rel: str) -> bool:
    """Return True if `rel` (POSIX relative path) is tracked by git in `repo`."""
    res = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "--error-unmatch", rel],
        capture_output=True,
        text=True,
    )
    return res.returncode == 0


def _exclude_markers(overlay_name: str) -> tuple[str, str]:
    return f"# stratum:{overlay_name}:begin", f"# stratum:{overlay_name}:end"


def update_git_exclude(common_dir: Path, overlay_name: str, entries: list[str]) -> None:
    """Write or merge a managed exclude block in <common_dir>/info/exclude."""
    exclude = common_dir / "info" / "exclude"
    begin, end = _exclude_markers(overlay_name)
    existing: list[str] = []
    if exclude.is_file():
        text = exclude.read_text(encoding="utf-8")
        start, stop = text.find(begin), text.find(end)
        if start != -1 and stop != -1 and stop >= start:
            inner = text[start + len(begin):stop]
            existing = [line.strip() for line in inner.splitlines() if line.strip()]
    merged = sorted({e.replace("\\", "/") for e in existing + entries if e.strip()})
    if not merged:
        remove_git_exclude(common_dir, overlay_name)
        return
    upsert_managed_block(exclude, begin, end, "\n".join(merged))


def remove_git_exclude(common_dir: Path, overlay_name: str) -> None:
    """Remove the managed exclude block for `overlay_name` from <common_dir>/info/exclude."""
    exclude = common_dir / "info" / "exclude"
    begin, end = _exclude_markers(overlay_name)
    if exclude.is_file():
        remove_managed_block(exclude, begin, end)
