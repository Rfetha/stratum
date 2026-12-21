"""Single-tree upstream skill lockfile sync/check/outdated/update engine."""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import tomllib
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath, PureWindowsPath

from stratum.fs import atomic_replace_dir

LOCAL = "local"
DEFAULT_SKILLS_DIR = "skills"
_SHA = re.compile(r"[0-9a-f]{40}")
_PREFIX = re.compile(rb"\b(?:superpowers|mattpocock-skills):(?=[a-z])")


class SyncError(Exception):
    """Lockfile, download, or patch error; target skill tree remains untouched."""


@dataclass(frozen=True)
class Entry:
    name: str
    repo: str  # "owner/repo" or LOCAL
    ref: str
    commit: str
    path: str

    @property
    def is_local(self) -> bool:
        return self.repo == LOCAL


@dataclass(frozen=True)
class LockConfig:
    skills_dir: str
    entries: list[Entry]


Fetch = Callable[[Entry, Path], Path]
Resolve = Callable[[str, str], str]


def _escapes_checkout(path: str) -> bool:
    # Why: entry.path is joined onto the extracted tarball root; ".." or an absolute path would read outside it.
    posix, win = PurePosixPath(path), PureWindowsPath(path)
    return posix.is_absolute() or win.is_absolute() or ".." in posix.parts or ".." in win.parts


def load_lock(lock_path: Path) -> LockConfig:
    try:
        raw = tomllib.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise SyncError(f"{lock_path}: unreadable: {exc}") from exc
    skills_dir = str(raw.get("skills_dir", DEFAULT_SKILLS_DIR))
    entries: list[Entry] = []
    seen: set[str] = set()
    for i, item in enumerate(raw.get("skill", [])):
        try:
            entry = Entry(**{k: item[k] for k in ("name", "repo", "ref", "commit", "path")})
        except KeyError as exc:
            raise SyncError(f"{lock_path}: entry #{i} missing field {exc}") from exc
        if entry.name in seen:
            raise SyncError(f"{lock_path}: duplicate skill '{entry.name}'")
        if not entry.is_local and not _SHA.fullmatch(entry.commit):
            raise SyncError(f"{lock_path}: '{entry.name}' commit is not a 40-char sha: {entry.commit!r}")
        if not entry.is_local and _escapes_checkout(entry.path):
            raise SyncError(f"{lock_path}: '{entry.name}' path escapes the upstream checkout: {entry.path!r}")
        seen.add(entry.name)
        entries.append(entry)
    return LockConfig(skills_dir=skills_dir, entries=entries)


def dump_lock(config: LockConfig, lock_path: Path) -> None:
    blocks = ["# Upstream skill lockfile. Update with `stratum upstream update`.\n"]
    if config.skills_dir != DEFAULT_SKILLS_DIR:
        blocks.append(f"skills_dir = {json.dumps(config.skills_dir)}\n")
    for e in config.entries:
        fields = "".join(f"{k} = {json.dumps(getattr(e, k))}\n" for k in ("name", "repo", "ref", "commit", "path"))
        blocks.append("[[skill]]\n" + fields)
    lock_path.write_text("\n".join(blocks), encoding="utf-8", newline="\n")


def strip_prefixes(text: str) -> str:
    return _PREFIX.sub(b"", text.encode("utf-8")).decode("utf-8")


def _render(root: Path, config: LockConfig, fetch: Fetch, work: Path) -> Path:
    out = work / "skills"
    out.mkdir()
    skills_root = root / config.skills_dir
    for e in config.entries:
        dest = out / e.name
        if e.is_local:
            src = skills_root / e.name
            if not src.is_dir():
                raise SyncError(f"local skill '{e.name}' missing under {src}")
        else:
            src = fetch(e, work / "fetch" / e.name)
        shutil.copytree(src, dest)
        if not e.is_local:
            for md in dest.rglob("*.md"):
                md.write_bytes(_PREFIX.sub(b"", md.read_bytes()))
        patch = root / "patches" / f"{e.name}.patch"
        if patch.is_file():
            # Why: work dir is outside any repo and core.autocrlf=false prevents CRLF drift.
            r = subprocess.run(
                ["git", "-c", "core.autocrlf=false", "apply", f"--directory=skills/{e.name}", str(patch)],
                cwd=work,
                capture_output=True,
                text=True,
            )
            if r.returncode != 0:
                raise SyncError(f"{patch.name} failed to apply: {r.stderr.strip()}")
    return out


def build(root: Path, config: LockConfig, fetch: Fetch) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        rendered = _render(root, config, fetch, Path(tmp))
        atomic_replace_dir(root / config.skills_dir, rendered)


def _files(tree: Path) -> dict[str, bytes]:
    if not tree.is_dir():
        return {}
    return {p.relative_to(tree).as_posix(): p.read_bytes() for p in tree.rglob("*") if p.is_file()}


def check(root: Path, config: LockConfig, fetch: Fetch) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        want = _files(_render(root, config, fetch, Path(tmp)))
    have = _files(root / config.skills_dir)
    return [
        f"{config.skills_dir}/{rel}"
        for rel in sorted(want.keys() | have.keys())
        if want.get(rel) != have.get(rel)
    ]


def outdated(entries: list[Entry], resolve: Resolve) -> list[tuple[Entry, str]]:
    heads: dict[tuple[str, str], str] = {}
    result: list[tuple[Entry, str]] = []
    for e in entries:
        if e.is_local:
            continue
        key = (e.repo, e.ref)
        if key not in heads:
            heads[key] = resolve(*key)
        if heads[key] != e.commit:
            result.append((e, heads[key]))
    return result


def update(
    root: Path,
    lock_path: Path,
    names: list[str],
    resolve: Resolve,
    fetch: Fetch,
) -> list[tuple[Entry, str]]:
    config = load_lock(lock_path)
    unknown = set(names) - {e.name for e in config.entries}
    if unknown:
        raise SyncError(f"not in lockfile: {', '.join(sorted(unknown))}")
    selected = [e for e in config.entries if not names or e.name in names]
    changed = outdated(selected, resolve)
    if not changed:
        return []
    new_shas = {e.name: sha for e, sha in changed}
    updated_entries = [
        replace(e, commit=new_shas[e.name]) if e.name in new_shas else e
        for e in config.entries
    ]
    new_config = LockConfig(skills_dir=config.skills_dir, entries=updated_entries)
    build(root, new_config, fetch)
    dump_lock(new_config, lock_path)
    return changed


def _http(url: str, headers: dict[str, str]) -> bytes:
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers = {**headers, "Authorization": f"Bearer {token}"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as resp:
            return resp.read()
    except (urllib.error.URLError, TimeoutError, http.client.HTTPException) as exc:
        raise SyncError(f"{url}: {exc}") from exc


def github_fetch(entry: Entry, scratch: Path) -> Path:
    scratch.mkdir(parents=True)
    cache_root = scratch.parent / "_tar_cache"
    cache_root.mkdir(parents=True, exist_ok=True)
    top_dir = cache_root / f"{entry.repo.replace('/', '__')}-{entry.commit}"
    if not top_dir.is_dir():
        archive = cache_root / f"{top_dir.name}.tar.gz"
        archive.write_bytes(_http(f"https://codeload.github.com/{entry.repo}/tar.gz/{entry.commit}", {}))
        extract_tmp = cache_root / f"{top_dir.name}.x"
        with tarfile.open(archive) as tar:
            tar.extractall(extract_tmp, filter="data")
        (extracted,) = extract_tmp.iterdir()
        extracted.rename(top_dir)
        extract_tmp.rmdir()
        archive.unlink(missing_ok=True)
    src = top_dir / entry.path
    if not src.is_dir():
        raise SyncError(f"{entry.name}: {entry.path} @ {entry.commit[:7]} missing upstream")
    return src


def github_resolve(repo: str, ref: str) -> str:
    sha = _http(
        f"https://api.github.com/repos/{repo}/commits/{ref}",
        {"Accept": "application/vnd.github.sha"},
    ).decode("utf-8").strip()
    if not _SHA.fullmatch(sha):
        raise SyncError(f"{repo}@{ref}: unexpected response {sha[:60]!r}")
    return sha
