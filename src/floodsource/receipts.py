"""Stage receipts: a JSON record of what each pipeline stage did.

A receipt answers "which files, which settings and which code made this
output?". Each file gets a SHA-256 fingerprint: if even one byte of the file
changes, the fingerprint changes. Receipts go to outputs/receipts/<stage>.json.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any, Iterable

# Libraries whose versions are recorded in every receipt.
TRACKED_PACKAGES = ["floodsource", "numpy", "pandas", "rasterio", "geopandas", "pydantic", "whitebox", "earthengine-api"]


def sha256_file(path: str | Path, chunk_size: int = 1 << 20) -> str:
    """Return the SHA-256 fingerprint of a file, read in 1 MB chunks (works for large rasters)."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_state(repo_dir: str | Path = ".") -> dict[str, Any]:
    """Return the current git commit and whether there are uncommitted changes.

    Outside a git repository (or without git installed) the commit is "unknown".
    """
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=repo_dir, capture_output=True, text=True, check=True
        ).stdout.strip()
        status = subprocess.run(
            ["git", "status", "--porcelain"], cwd=repo_dir, capture_output=True, text=True, check=True
        ).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return {"commit": "unknown", "uncommitted_changes": None}
    return {"commit": commit, "uncommitted_changes": bool(status.strip())}


def software_versions() -> dict[str, str]:
    """Return Python and tracked library versions ("not installed" if missing)."""
    versions = {"python": platform.python_version()}
    for name in TRACKED_PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = "not installed"
    return versions


def _file_entries(paths: Iterable[str | Path]) -> list[dict[str, str]]:
    entries = []
    for p in paths:
        p = Path(p)
        if not p.is_file():
            raise FileNotFoundError(f"Receipt file does not exist: {p}")
        entries.append({"path": str(p), "sha256": sha256_file(p)})
    return entries


def write_receipt(
    stage: str,
    *,
    receipts_dir: str | Path,
    config_path: str | Path,
    inputs: Iterable[str | Path] = (),
    outputs: Iterable[str | Path] = (),
    parameters: dict[str, Any] | None = None,
    repo_dir: str | Path = ".",
) -> Path:
    """Write <receipts_dir>/<stage>.json and return its path.

    `parameters` must be JSON-friendly (numbers, strings, lists, dicts).
    Every input and output file must exist, so a receipt never lists a file
    that was not really there.
    """
    if not stage or "/" in stage:
        raise ValueError(f"Invalid stage name: {stage!r}")
    receipt = {
        "stage": stage,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git": git_state(repo_dir),
        "config": {"path": str(config_path), "sha256": sha256_file(config_path)},
        "inputs": _file_entries(inputs),
        "parameters": parameters or {},
        "outputs": _file_entries(outputs),
        "software": software_versions(),
    }
    receipts_dir = Path(receipts_dir)
    receipts_dir.mkdir(parents=True, exist_ok=True)
    out = receipts_dir / f"{stage}.json"
    out.write_text(json.dumps(receipt, indent=2) + "\n")
    return out
