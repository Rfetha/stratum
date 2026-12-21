"""Generic workspace-scoped overlay fetching, manifest parsing, and git-excluded repo attach/detach."""

from __future__ import annotations

import json
import operator
import re
import shutil
import subprocess
import tarfile
import tempfile
import tomllib
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from stratum import __version__
from stratum.core import overlays_dir
from stratum.fs import (
    atomic_replace_dir,
    git_common_dir,
    git_is_tracked,
    is_link,
    is_onedrive_path,
    link_target,
    make_dir_link,
    norm_key,
    remove_git_exclude,
    remove_link,
    remove_managed_block,
    same_path,
    update_git_exclude,
    upsert_managed_block,
    write_json_atomic,
)
from stratum.state import OverlayRecord, RepoAttachRecord, State, load_state, save_state

MANIFEST_NAME = "stratum-overlay.toml"
EXCLUDE_FROM_MATERIALIZE = {
    ".git",
    ".github",
    "scripts",
    "tests",
    "patches",
    "skills.lock",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
}

_SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
_CLAUSE_RE = re.compile(r"^(>=|<=|==|!=|>|<)\s*(v?\d+\.\d+\.\d+)$")
_OPS = {
    ">=": operator.ge,
    "<=": operator.le,
    "==": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    "<": operator.lt,
}


class OverlayError(Exception):
    """Manifest, version compatibility, fetch, or overlay conflict error."""


@dataclass(frozen=True)
class OverlayManifest:
    name: str
    version: str
    requires_core: str
    core_repo: str | None = None
    core_pin: str | None = None
    rules_file: str | None = None
    skills_dir: str | None = None
    mcp_file: str | None = None
    lsp_opencode: str | None = None
    mailmap: str | None = None


def _overlay_markers(name: str) -> tuple[str, str]:
    return f"<!-- stratum:overlay:{name}:begin -->", f"<!-- stratum:overlay:{name}:end -->"


def _parse_semver(version: str) -> tuple[int, int, int]:
    m = _SEMVER_RE.match(version.strip())
    if not m:
        raise OverlayError(f"Invalid semver version: {version!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def check_semver(version: str, spec: str) -> bool:
    """Return True if `version` satisfies comma-separated comparator spec (e.g. '>=1.0.0,<2.0.0')."""
    v = _parse_semver(version)
    clauses = [c.strip() for c in spec.split(",") if c.strip()]
    if not clauses:
        return True
    for clause in clauses:
        m = _CLAUSE_RE.match(clause)
        if not m:
            raise OverlayError(f"Invalid semver constraint: {clause!r}")
        op_fn = _OPS[m.group(1)]
        target = _parse_semver(m.group(2))
        if not op_fn(v, target):
            return False
    return True


def parse_manifest(path: Path) -> OverlayManifest:
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise OverlayError(f"{path}: unreadable manifest: {exc}") from exc
    ov = raw.get("overlay")
    if not isinstance(ov, dict) or not ov.get("name") or not ov.get("version"):
        raise OverlayError(f"{path}: [overlay] requires 'name' and 'version'")
    return OverlayManifest(
        name=str(ov["name"]),
        version=str(ov["version"]),
        requires_core=str(ov.get("requires_core", ">=0.0.0")),
        core_repo=str(ov["core_repo"]) if ov.get("core_repo") else None,
        core_pin=str(ov["core_pin"]) if ov.get("core_pin") else None,
        rules_file=(raw.get("rules") or {}).get("file"),
        skills_dir=(raw.get("skills") or {}).get("dir"),
        mcp_file=(raw.get("mcp") or {}).get("file"),
        lsp_opencode=(raw.get("lsp") or {}).get("opencode"),
        mailmap=(raw.get("git") or {}).get("mailmap"),
    )


def _active_gh_user() -> str | None:
    res = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True)
    return res.stdout.strip() if res.returncode == 0 and res.stdout.strip() else None


def _copy_overlay_tree(src: Path, dest: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / "overlay"
        shutil.copytree(
            src,
            staged,
            ignore=shutil.ignore_patterns(*EXCLUDE_FROM_MATERIALIZE),
        )
        atomic_replace_dir(dest, staged)


def _parse_github_source(source: str, ref_override: str | None) -> tuple[str, str, str]:
    body = source.removeprefix("github:")
    if "@" in body:
        repo_part, inline_ref = body.rsplit("@", 1)
    else:
        repo_part, inline_ref = body, ""
    if "/" not in repo_part:
        raise OverlayError(f"Invalid github overlay source: {source!r} (expected github:owner/repo[@ref])")
    owner, repo = repo_part.split("/", 1)
    ref = ref_override or inline_ref or "HEAD"
    return owner, repo, ref


def _extract_github_tarball(archive: Path, out_dir: Path) -> Path:
    with tarfile.open(archive) as tar:
        tar.extractall(out_dir, filter="data")
    dirs = [p for p in out_dir.iterdir() if p.is_dir()]
    if len(dirs) != 1:
        raise OverlayError(f"Unexpected tarball layout from overlay archive: {dirs}")
    return dirs[0]


def fetch_overlay_to_staging(
    source: str,
    ref_override: str | None,
    staging: Path,
) -> tuple[Path, str, str | None]:
    """Fetch overlay source into staging dir; returns (root_dir, resolved_ref, commit_sha_or_none)."""
    if source.startswith("local:"):
        local_path = Path(source.removeprefix("local:")).resolve()
        if not local_path.is_dir():
            raise OverlayError(f"Local overlay directory not found: {local_path}")
        if not (local_path / MANIFEST_NAME).is_file():
            raise OverlayError(f"Missing {MANIFEST_NAME} in {local_path}")
        return local_path, ref_override or "local", None

    if source.startswith("github:"):
        owner, repo, ref = _parse_github_source(source, ref_override)
        archive = staging / "overlay.tar.gz"
        staging.mkdir(parents=True, exist_ok=True)
        # Prefer `gh api` so private org repos authenticate seamlessly via existing keyring.
        gh_res = subprocess.run(
            ["gh", "api", f"repos/{owner}/{repo}/tarball/{ref}"],
            capture_output=True,
        )
        if gh_res.returncode == 0 and gh_res.stdout:
            archive.write_bytes(gh_res.stdout)
            extracted = _extract_github_tarball(archive, staging / "x")
            sha_match = re.search(r"-([0-9a-f]{7,40})$", extracted.name)
            return extracted, ref, sha_match.group(1) if sha_match else None

        # Fallback for public repos when gh is unavailable or unauthed for that repo.
        url = f"https://codeload.github.com/{owner}/{repo}/tar.gz/{ref}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url), timeout=60) as resp:
                archive.write_bytes(resp.read())
            extracted = _extract_github_tarball(archive, staging / "x")
            return extracted, ref, None
        except (urllib.error.URLError, TimeoutError) as exc:
            user = _active_gh_user() or "unknown"
            raise OverlayError(
                f"Failed to fetch {owner}/{repo}@{ref} (active gh user: {user}). "
                f"If this is a private repo, try `gh auth switch` or check access. ({exc})"
            ) from exc

    raise OverlayError(f"Unsupported overlay source {source!r}; use github:owner/repo[@ref] or local:<path>")


def _is_same_overlay_repo(candidate: Path, overlay_name: str) -> bool:
    manifest = candidate / MANIFEST_NAME
    if not manifest.is_file():
        return False
    try:
        return parse_manifest(manifest).name == overlay_name
    except OverlayError:
        return False


def discover_workspace_repos(workspace: Path, overlay_name: str) -> list[Path]:
    """Find git repos directly under workspace plus any worktrees located inside workspace."""
    ws = workspace.resolve()
    if not ws.is_dir():
        return []
    ws_norm = norm_key(ws).rstrip("\\/")
    found: dict[str, Path] = {}

    def _add(p: Path) -> None:
        rp = p.resolve()
        if not rp.is_dir() or not (rp / ".git").exists():
            return
        if _is_same_overlay_repo(rp, overlay_name):
            return
        found[norm_key(rp)] = rp

    for child in sorted(ws.iterdir()):
        if not child.is_dir():
            continue
        if (child / ".git").exists():
            _add(child)
            wt_res = subprocess.run(
                ["git", "-C", str(child), "worktree", "list", "--porcelain"],
                capture_output=True,
                text=True,
            )
            if wt_res.returncode == 0:
                for line in wt_res.stdout.splitlines():
                    if not line.startswith("worktree "):
                        continue
                    wt_path = Path(line.removeprefix("worktree ").strip())
                    wt_norm = norm_key(wt_path)
                    if wt_norm.startswith(ws_norm + "\\") or wt_norm.startswith(ws_norm + "/"):
                        _add(wt_path)
    return [found[k] for k in sorted(found)]


def translate_mcp_to_opencode(mcp_data: dict) -> dict:
    """Translate standard mcpServers JSON into OpenCode `mcp.<name>` schema."""
    out: dict = {}
    for name, spec in (mcp_data.get("mcpServers") or {}).items():
        if not isinstance(spec, dict):
            continue
        if "url" in spec:
            out[name] = {"type": "remote", "url": spec["url"]}
        else:
            cmd = [spec["command"], *(spec.get("args") or [])]
            entry: dict = {"type": "local", "command": cmd}
            if spec.get("env"):
                entry["environment"] = dict(spec["env"])
            out[name] = entry
    return out


def _sync_repo_skill(src: Path, dst: Path, skill_mode: str) -> None:
    if skill_mode == "copy":
        if is_link(dst):
            remove_link(dst)
        atomic_replace_dir(dst, src)
    else:
        if is_link(dst):
            if same_path(link_target(dst), src):
                return
            remove_link(dst)
        elif dst.exists():
            shutil.rmtree(dst)
        make_dir_link(src, dst)


def attach_overlay_to_repo(
    repo: Path,
    overlay_dir: Path,
    manifest: OverlayManifest,
    home: Path,
    state: State,
    *,
    dry_run: bool = False,
) -> tuple[RepoAttachRecord | None, list[str]]:
    """Attach overlay files to one repo without touching tracked files or foreign untracked JSON."""
    warnings: list[str] = []
    rkey = norm_key(repo)

    # Max 1 overlay per repo in v1.
    for other_name, other_ov in state.overlays.items():
        if other_name != manifest.name and rkey in other_ov.attached_repos:
            warnings.append(f"{repo}: already attached to overlay '{other_name}'; skipping '{manifest.name}'")
            return None, warnings

    common = git_common_dir(repo)
    if common is None:
        warnings.append(f"{repo}: not a valid git repository; skipped")
        return None, warnings

    prev_rec = None
    if manifest.name in state.overlays:
        prev_rec = state.overlays[manifest.name].attached_repos.get(rkey)
    prev_managed = set(prev_rec.managed_files) if prev_rec else set()

    skill_mode = "copy" if is_onedrive_path(repo) else "link"
    planned: list[str] = []
    skipped_tracked: list[str] = []

    def _can_write(rel: str, *, check_foreign_json: bool = False) -> bool:
        if git_is_tracked(repo, rel):
            skipped_tracked.append(rel)
            warnings.append(f"{repo}: '{rel}' is tracked in git; left untouched")
            return False
        abs_p = repo / rel
        if check_foreign_json and (abs_p.exists() or is_link(abs_p)) and rel not in prev_managed:
            warnings.append(f"{repo}: untracked '{rel}' is not managed by stratum; left untouched")
            return False
        return True

    rules_src = overlay_dir / manifest.rules_file if manifest.rules_file else None
    has_rules = bool(rules_src and rules_src.is_file())
    if has_rules:
        if _can_write("CLAUDE.local.md"):
            planned.append("CLAUDE.local.md")
        ag_rule_rel = f".agents/rules/stratum-{manifest.name}.md"
        if _can_write(ag_rule_rel):
            planned.append(ag_rule_rel)
        if _can_write("AGENTS.md"):
            planned.append("AGENTS.md")

    mcp_src = overlay_dir / manifest.mcp_file if manifest.mcp_file else None
    has_mcp = bool(mcp_src and mcp_src.is_file())
    if has_mcp:
        if _can_write(".mcp.json", check_foreign_json=True):
            planned.append(".mcp.json")
        if _can_write(".pi/mcp.json", check_foreign_json=True):
            planned.append(".pi/mcp.json")

    lsp_src = overlay_dir / manifest.lsp_opencode if manifest.lsp_opencode else None
    has_lsp = bool(lsp_src and lsp_src.is_file())
    if (has_mcp or has_lsp or has_rules) and _can_write("opencode.json", check_foreign_json=True):
        planned.append("opencode.json")

    skill_entries: list[tuple[str, Path]] = []
    if manifest.skills_dir:
        sroot = overlay_dir / manifest.skills_dir
        if sroot.is_dir():
            for d in sorted(sroot.iterdir()):
                if d.is_dir() and (d / "SKILL.md").is_file():
                    skill_entries.append((d.name, d))
                    for prefix in (".claude/skills", ".agents/skills"):
                        rel = f"{prefix}/{d.name}"
                        if _can_write(rel):
                            planned.append(rel)

    if dry_run:
        return RepoAttachRecord(
            path=str(repo),
            common_dir=str(common),
            managed_files=sorted(set(planned)),
            skill_mode=skill_mode,
        ), warnings

    # Safety rule: write .git/info/exclude BEFORE creating any repo-local files.
    update_git_exclude(common, manifest.name, planned)

    begin, end = _overlay_markers(manifest.name)
    if has_rules and rules_src is not None:
        rules_text = rules_src.read_text(encoding="utf-8")
        abs_rules = rules_src.resolve().as_posix()
        try:
            tilde_rules = "~/" + rules_src.resolve().relative_to(home.resolve()).as_posix()
        except ValueError:
            tilde_rules = abs_rules
        if "CLAUDE.local.md" in planned:
            upsert_managed_block(repo / "CLAUDE.local.md", begin, end, f"@{tilde_rules}")
        ag_rule_rel = f".agents/rules/stratum-{manifest.name}.md"
        if ag_rule_rel in planned:
            upsert_managed_block(
                repo / ag_rule_rel,
                begin,
                end,
                f"@[stratum-{manifest.name}]({abs_rules})",
            )
        if "AGENTS.md" in planned:
            upsert_managed_block(repo / "AGENTS.md", begin, end, rules_text)

    if has_mcp and mcp_src is not None:
        mcp_data = json.loads(mcp_src.read_text(encoding="utf-8"))
        if ".mcp.json" in planned:
            write_json_atomic(repo / ".mcp.json", mcp_data)
        if ".pi/mcp.json" in planned:
            write_json_atomic(repo / ".pi/mcp.json", mcp_data)

    if "opencode.json" in planned:
        oc_data: dict = {"$schema": "https://opencode.ai/config.json"}
        if has_rules and rules_src is not None:
            oc_data["instructions"] = [rules_src.resolve().as_posix()]
        if has_lsp and lsp_src is not None:
            oc_data["lsp"] = json.loads(lsp_src.read_text(encoding="utf-8"))
        if has_mcp and mcp_src is not None:
            oc_data["mcp"] = translate_mcp_to_opencode(json.loads(mcp_src.read_text(encoding="utf-8")))
        write_json_atomic(repo / "opencode.json", oc_data)

    for sname, spath in skill_entries:
        for prefix in (".claude/skills", ".agents/skills"):
            rel = f"{prefix}/{sname}"
            if rel in planned:
                _sync_repo_skill(spath, repo / rel, skill_mode)

    # Remove stale managed files that are no longer in `planned`.
    for old_rel in sorted(prev_managed - set(planned)):
        _remove_repo_item(repo / old_rel, manifest.name)

    return RepoAttachRecord(
        path=str(repo),
        common_dir=str(common),
        managed_files=sorted(set(planned)),
        skill_mode=skill_mode,
    ), warnings


def _remove_repo_item(target: Path, overlay_name: str) -> None:
    if is_link(target):
        remove_link(target)
    elif target.is_dir():
        shutil.rmtree(target, ignore_errors=True)
    elif target.is_file():
        begin, end = _overlay_markers(overlay_name)
        if target.suffix == ".md":
            if not remove_managed_block(target, begin, end):
                target.unlink(missing_ok=True)
        else:
            target.unlink(missing_ok=True)


def _prune_empty_parents(repo: Path) -> None:
    for rel in (
        ".agents/rules",
        ".agents/skills",
        ".agents",
        ".claude/skills",
        ".claude",
        ".pi",
    ):
        d = repo / rel
        if d.is_dir() and not is_link(d):
            try:
                if not any(d.iterdir()):
                    d.rmdir()
            except OSError:
                pass


def detach_overlay_from_repo(
    repo_rec: RepoAttachRecord,
    overlay_name: str,
    state: State,
    *,
    exclude_key: str | None = None,
) -> None:
    repo = Path(repo_rec.path)
    if repo.is_dir():
        for rel in repo_rec.managed_files:
            _remove_repo_item(repo / rel, overlay_name)
        _prune_empty_parents(repo)

    # Ref-count shared <common_dir>/info/exclude across all attached repos in the same overlay.
    common = Path(repo_rec.common_dir)
    common_norm = norm_key(common)
    ov = state.overlays.get(overlay_name)
    still_shared = False
    if ov is not None:
        for k, other in ov.attached_repos.items():
            if k == (exclude_key or norm_key(repo)):
                continue
            if norm_key(other.common_dir) == common_norm and Path(other.path).is_dir():
                still_shared = True
                break
    if not still_shared and common.is_dir():
        remove_git_exclude(common, overlay_name)


def _configure_mailmap(mailmap_path: Path) -> str | None:
    cur = subprocess.run(
        ["git", "config", "--global", "--get", "mailmap.file"],
        capture_output=True,
        text=True,
    )
    if cur.returncode == 0 and cur.stdout.strip():
        if same_path(Path(cur.stdout.strip()), mailmap_path):
            return None
        return (
            f"git config mailmap.file is already set to '{cur.stdout.strip()}'; "
            f"not overwritten (overlay mailmap: {mailmap_path})"
        )
    subprocess.run(
        ["git", "config", "--global", "mailmap.file", str(mailmap_path)],
        check=True,
        capture_output=True,
    )
    return None


def _unconfigure_mailmap(overlay_dir: Path) -> None:
    cur = subprocess.run(
        ["git", "config", "--global", "--get", "mailmap.file"],
        capture_output=True,
        text=True,
    )
    if cur.returncode != 0 or not cur.stdout.strip():
        return
    ov_norm = norm_key(overlay_dir).rstrip("\\/")
    cur_norm = norm_key(cur.stdout.strip())
    if cur_norm.startswith(ov_norm + "\\") or cur_norm.startswith(ov_norm + "/"):
        subprocess.run(["git", "config", "--global", "--unset", "mailmap.file"], capture_output=True)


def add_overlay(
    home: Path,
    source: str,
    workspace: Path,
    *,
    ref: str | None = None,
    dev: bool = False,
    dry_run: bool = False,
) -> tuple[OverlayRecord, list[str]]:
    warnings: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        fetched_dir, resolved_ref, commit_sha = fetch_overlay_to_staging(source, ref, Path(tmp))
        manifest = parse_manifest(fetched_dir / MANIFEST_NAME)
        if not check_semver(__version__, manifest.requires_core):
            pin_hint = f"@{manifest.core_pin}" if manifest.core_pin else ""
            repo_hint = manifest.core_repo or "Rfetha/stratum"
            raise OverlayError(
                f"Overlay '{manifest.name}' requires core {manifest.requires_core}, "
                f"but installed stratum is {__version__}. "
                f"Run: uv tool install --force git+https://github.com/{repo_hint}.git{pin_hint}"
            )

        dest = overlays_dir(home) / manifest.name
        if not dry_run:
            if dev:
                if not source.startswith("local:"):
                    raise OverlayError("--dev requires a local:<path> overlay source")
                dest.parent.mkdir(parents=True, exist_ok=True)
                if is_link(dest):
                    remove_link(dest)
                elif dest.exists():
                    shutil.rmtree(dest)
                make_dir_link(fetched_dir, dest)
            else:
                _copy_overlay_tree(fetched_dir, dest)
            active_ov_dir = dest
        else:
            active_ov_dir = fetched_dir

        state = load_state(home)
        existing = state.overlays.get(manifest.name)
        workspaces = sorted(set((existing.workspaces if existing else []) + [str(workspace.resolve())]))
        attached = dict(existing.attached_repos) if existing else {}

        repos = discover_workspace_repos(workspace, manifest.name)
        for repo in repos:
            rec, w = attach_overlay_to_repo(
                repo, active_ov_dir, manifest, home, state, dry_run=dry_run
            )
            warnings += w
            if rec is not None:
                attached[norm_key(repo)] = rec

        record = OverlayRecord(
            name=manifest.name,
            version=manifest.version,
            source=source,
            ref=resolved_ref,
            commit=commit_sha,
            core_pin=manifest.core_pin,
            requires_core=manifest.requires_core,
            dev=dev,
            workspaces=workspaces,
            attached_repos=attached,
        )
        if not dry_run:
            state.overlays[manifest.name] = record
            save_state(home, state)
            if manifest.mailmap and (dest / manifest.mailmap).is_file():
                mw = _configure_mailmap(dest / manifest.mailmap)
                if mw:
                    warnings.append(mw)
        return record, warnings


def sync_overlays(home: Path, *, name: str | None = None, refetch: bool = False) -> list[str]:
    warnings: list[str] = []
    state = load_state(home)
    names = [name] if name else list(state.overlays.keys())
    for ov_name in names:
        ov = state.overlays.get(ov_name)
        if ov is None:
            raise OverlayError(f"Overlay '{ov_name}' is not installed")
        ov_dir = overlays_dir(home) / ov_name
        if refetch and not ov.dev:
            with tempfile.TemporaryDirectory() as tmp:
                fetched_dir, resolved_ref, commit_sha = fetch_overlay_to_staging(
                    ov.source, ov.ref, Path(tmp)
                )
                manifest = parse_manifest(fetched_dir / MANIFEST_NAME)
                if not check_semver(__version__, manifest.requires_core):
                    warnings.append(
                        f"Overlay '{ov_name}' update requires core {manifest.requires_core} "
                        f"(installed: {__version__}); skipped."
                    )
                    continue
                _copy_overlay_tree(fetched_dir, ov_dir)
                ov.version = manifest.version
                ov.ref = resolved_ref
                ov.commit = commit_sha
                ov.core_pin = manifest.core_pin
                ov.requires_core = manifest.requires_core
        if not (ov_dir / MANIFEST_NAME).is_file():
            warnings.append(f"Overlay '{ov_name}' dir missing: {ov_dir}")
            continue
        manifest = parse_manifest(ov_dir / MANIFEST_NAME)

        # Prune deleted repos safely
        for rkey in list(ov.attached_repos.keys()):
            rec = ov.attached_repos[rkey]
            if not Path(rec.path).is_dir():
                detach_overlay_from_repo(rec, ov_name, state, exclude_key=rkey)
                del ov.attached_repos[rkey]
                warnings.append(f"Pruned missing repo from '{ov_name}': {rec.path}")

        # Re-scan all registered workspaces
        for ws in ov.workspaces:
            for repo in discover_workspace_repos(Path(ws), ov_name):
                rec, w = attach_overlay_to_repo(repo, ov_dir, manifest, home, state)
                warnings += w
                if rec is not None:
                    ov.attached_repos[norm_key(repo)] = rec
    save_state(home, state)
    return warnings


def remove_overlay(home: Path, name: str) -> list[str]:
    warnings: list[str] = []
    state = load_state(home)
    ov = state.overlays.get(name)
    if ov is None:
        raise OverlayError(f"Overlay '{name}' is not installed")
    for rkey, rec in list(ov.attached_repos.items()):
        detach_overlay_from_repo(rec, name, state, exclude_key=rkey)
        del ov.attached_repos[rkey]
    ov_dir = overlays_dir(home) / name
    _unconfigure_mailmap(ov_dir)
    if is_link(ov_dir):
        remove_link(ov_dir)
    elif ov_dir.exists():
        shutil.rmtree(ov_dir, ignore_errors=True)
    del state.overlays[name]
    save_state(home, state)
    return warnings
