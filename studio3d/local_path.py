# SPDX-License-Identifier: GPL-3.0-or-later
"""Reject linked paths and Windows alternate streams for local file operations."""
from pathlib import Path
from os import fspath


def local_path(value):
    raw = fspath(value)
    if raw.startswith(("//", "\\\\")):
        raise ValueError("Use a local path, not a network or device path")
    path = Path(raw)
    if path.drive.startswith("\\") or ".." in path.parts or ":" in raw[len(path.drive):]:
        raise ValueError("Use an ordinary local path without parent traversal or streams")
    path = path.absolute()
    if any(part.is_symlink() or part.is_junction() for part in (path, *path.parents)):
        raise ValueError("Linked paths are not supported")
    return path
