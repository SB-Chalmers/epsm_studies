"""Record which code produced a study run, well enough to rebuild it.

A recorded run must name the exact source of every EPSM package it imported.
``code_provenance`` records each package's version, install location and, for a
git checkout, its commit. It refuses a checkout with uncommitted changes unless
``allow_dirty`` is set, and then saves the full diff beside the manifest rather
than only a hash of it. ``check_unchanged`` confirms at the end of a run that no
checkout moved while it ran, and ``archive_outputs`` keeps raw outputs in a
fixed place with a checksum.

Examples
--------
>>> record = code_provenance(["json"])
>>> record["json"]["installed"]
True
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import importlib.util
import shutil
import subprocess
import tarfile
from collections.abc import Iterable, Mapping
from pathlib import Path

#: Every package of the EPSM platform. Record all of them, installed or not,
#: so a manifest shows which were absent.
EPSM_PACKAGES = (
    "epsm",
    "epsm_core",
    "epsm_data",
    "epsm_rc",
    "epsm_lca",
    "epsm_db",
    "epsm_workflows",
    "epsm_studies",
    "smhi2epw",
)


class DirtyCheckoutError(RuntimeError):
    """A package was imported from a checkout with uncommitted changes."""


def _git(path, *args):
    result = subprocess.run(
        ["git", "-C", str(path), *args], capture_output=True, text=True, check=False
    )
    return result.stdout if result.returncode == 0 else None


def _checkout(path):
    """Top of the git checkout holding ``path``, or None for an installed copy."""
    top = _git(path, "rev-parse", "--show-toplevel")
    return Path(top.strip()) if top else None


def _version(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def package_source(name):
    """Version, location and git state of one importable package.

    The package is located without being imported. ``dirty`` lists tracked
    files with changes and untracked files inside the checkout.
    """
    spec = importlib.util.find_spec(name)
    if spec is None or spec.origin in (None, "built-in", "frozen"):
        return {"installed": spec is not None, "version": _version(name)}
    location = Path(spec.origin).resolve().parent
    record = {
        "installed": True,
        "version": _version(name),
        "location": str(location),
    }
    # A copy installed into site-packages is not its checkout, even when the
    # environment lives inside some other git repository.
    top = None if "site-packages" in location.parts else _checkout(location)
    if top is None:
        return record
    status = _git(top, "status", "--porcelain", "--untracked-files=all") or ""
    record.update(
        checkout=str(top),
        commit=(_git(top, "rev-parse", "HEAD") or "").strip() or None,
        branch=(_git(top, "branch", "--show-current") or "").strip() or None,
        dirty=sorted(line[3:] for line in status.splitlines() if line.strip()),
    )
    return record


def _full_diff(top):
    """Tracked changes against HEAD plus the contents of untracked files."""
    diff = _git(top, "diff", "--binary", "HEAD") or ""
    untracked = _git(top, "ls-files", "--others", "--exclude-standard") or ""
    for path in untracked.splitlines():
        extra = subprocess.run(
            ["git", "-C", str(top), "diff", "--binary", "--no-index", "/dev/null", path],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        diff += extra
    return diff


def code_provenance(
    packages: Iterable[str] = EPSM_PACKAGES,
    *,
    diffs: Path | str | None = None,
    allow_dirty: bool = False,
) -> dict:
    """Record the source of each package before a recorded run starts.

    Parameters
    ----------
    packages : iterable of str, optional
        Importable package names. All EPSM packages by default.
    diffs : path, optional
        Folder for the full diff of each checkout with uncommitted changes.
        Needed with ``allow_dirty``.
    allow_dirty : bool, optional
        Accept checkouts with uncommitted changes and save their diffs. False
        by default, which refuses them.

    Returns
    -------
    dict
        ``{package: source}``; a saved diff adds ``diff_path`` and
        ``diff_sha256``.

    Raises
    ------
    DirtyCheckoutError
        When a checkout has uncommitted changes and ``allow_dirty`` is False.
    """
    if allow_dirty and diffs is None:
        raise ValueError("allow_dirty needs a diffs folder to save each diff")
    record = {name: package_source(name) for name in packages}
    dirty = {name: r for name, r in record.items() if r.get("dirty")}
    if dirty and not allow_dirty:
        listed = "; ".join(
            f"{name} ({r['checkout']}: {', '.join(r['dirty'][:3])})"
            for name, r in dirty.items()
        )
        raise DirtyCheckoutError(
            f"Commit or stash changes before a recorded run, or pass "
            f"allow_dirty=True with a diffs folder: {listed}"
        )
    for name, source in dirty.items():
        folder = Path(diffs)
        folder.mkdir(parents=True, exist_ok=True)
        text = _full_diff(source["checkout"])
        path = folder / f"{name}.patch"
        path.write_text(text)
        source["diff_path"] = str(path)
        source["diff_sha256"] = hashlib.sha256(text.encode()).hexdigest()
    return record


def check_unchanged(recorded: Mapping) -> list[str]:
    """List packages whose source changed since ``code_provenance`` recorded it.

    Call it when a run finishes. An empty list means every checkout is still
    at its recorded commit with the same changes.
    """
    changed = []
    for name, before in recorded.items():
        now = package_source(name)
        for key in ("version", "location", "commit", "dirty"):
            if before.get(key) != now.get(key):
                changed.append(f"{name}: {key} changed")
                break
        else:
            if before.get("diff_sha256"):
                diff = _full_diff(before["checkout"])
                if hashlib.sha256(diff.encode()).hexdigest() != before["diff_sha256"]:
                    changed.append(f"{name}: uncommitted changes differ")
    return changed


def archive_outputs(directory: Path | str, destination: Path | str) -> dict:
    """Pack a run's raw outputs into ``destination`` and return its checksum.

    The archive is named after the run folder. An existing archive with the
    same name is never overwritten.

    Returns
    -------
    dict
        ``path``, ``sha256`` and ``bytes`` of the archive, for the manifest.
    """
    directory, destination = Path(directory), Path(destination)
    if not directory.is_dir():
        raise ValueError(f"{directory} is not a folder")
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"{directory.name}.tar.gz"
    if target.exists():
        raise FileExistsError(f"{target} exists; archives are not overwritten")
    partial = target.with_suffix(".partial")
    with tarfile.open(partial, "w:gz") as archive:
        archive.add(directory, arcname=directory.name)
    shutil.move(partial, target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    return {"path": str(target), "sha256": digest, "bytes": target.stat().st_size}
