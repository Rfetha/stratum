"""Zip backup for personal rules/skills, shared memory, and state.json."""

from __future__ import annotations

import zipfile
from datetime import datetime
from pathlib import Path

from stratum.state import stratum_dir


def create_backup(home: Path, dest: Path | None = None) -> Path:
    """Create a zip archive containing personal/, memory/, and state.json (follows symlinks)."""
    sroot = stratum_dir(home)
    if dest is None:
        backups = sroot / "backups"
        backups.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = backups / f"stratum-backup-{stamp}.zip"
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        state_file = sroot / "state.json"
        if state_file.is_file():
            zf.write(state_file, arcname="state.json")
        for sub in ("personal", "memory"):
            base = sroot / sub
            if not base.exists():
                continue
            resolved = base.resolve()
            if not resolved.is_dir():
                continue
            for item in sorted(resolved.rglob("*")):
                if item.is_file():
                    rel = item.relative_to(resolved).as_posix()
                    zf.write(item, arcname=f"{sub}/{rel}")
    return dest
