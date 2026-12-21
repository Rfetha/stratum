"""Persistent machine state stored at ~/.stratum/state.json."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from stratum.fs import write_json_atomic

SCHEMA_VERSION = 1


@dataclass
class CoreState:
    version: str
    mode: str  # "packaged" | "dev"
    dev_source: str | None = None
    shared_home: str | None = None


@dataclass
class RepoAttachRecord:
    path: str
    common_dir: str
    managed_files: list[str] = field(default_factory=list)
    skill_mode: str = "link"  # "link" | "copy"


@dataclass
class OverlayRecord:
    name: str
    version: str
    source: str
    ref: str
    commit: str | None = None
    core_pin: str | None = None
    requires_core: str = ">=0.0.0"
    dev: bool = False
    workspaces: list[str] = field(default_factory=list)
    attached_repos: dict[str, RepoAttachRecord] = field(default_factory=dict)


@dataclass
class State:
    schema_version: int = SCHEMA_VERSION
    core: CoreState | None = None
    overlays: dict[str, OverlayRecord] = field(default_factory=dict)


def stratum_dir(home: Path) -> Path:
    return home / ".stratum"


def state_path(home: Path) -> Path:
    return stratum_dir(home) / "state.json"


def load_state(home: Path) -> State:
    path = state_path(home)
    if not path.is_file():
        return State()
    raw = json.loads(path.read_text(encoding="utf-8"))
    core_raw = raw.get("core")
    core = CoreState(**core_raw) if isinstance(core_raw, dict) else None
    overlays: dict[str, OverlayRecord] = {}
    for name, o_raw in (raw.get("overlays") or {}).items():
        repos = {
            key: RepoAttachRecord(**r_raw)
            for key, r_raw in (o_raw.get("attached_repos") or {}).items()
        }
        overlays[name] = OverlayRecord(
            name=o_raw.get("name", name),
            version=o_raw.get("version", "0.0.0"),
            source=o_raw.get("source", ""),
            ref=o_raw.get("ref", "HEAD"),
            commit=o_raw.get("commit"),
            core_pin=o_raw.get("core_pin"),
            requires_core=o_raw.get("requires_core", ">=0.0.0"),
            dev=bool(o_raw.get("dev", False)),
            workspaces=list(o_raw.get("workspaces") or []),
            attached_repos=repos,
        )
    return State(
        schema_version=int(raw.get("schema_version", SCHEMA_VERSION)),
        core=core,
        overlays=overlays,
    )


def save_state(home: Path, state: State) -> None:
    write_json_atomic(state_path(home), asdict(state))
