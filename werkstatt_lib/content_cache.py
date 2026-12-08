# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""The posts and pages of a folder, read once and kept until a file changes.

A single request answers from these folders several times over, so a folder
whose files are all unchanged is handed out as it was read. When one file
changes, only that file is read again: every other entry depends on nothing
but its own file and the reading speed, and is kept (L-08). Reading every
file anew after each save made saving take seconds with a few thousand posts,
and more than ten seconds with five thousand on a slower computer.
"""
from __future__ import annotations

import os
import threading as _threading
from pathlib import Path
from typing import Any, Callable

_CONTENT_CACHE: dict[tuple[str, int], tuple[tuple, list[dict[str, Any]]]] = {}
_CONTENT_CACHE_LOCK = _threading.RLock()
_CONTENT_CACHE_MAX_FOLDERS = 8
# Per folder: file name -> (its identity in the signature, its entry).
_CONTENT_FILE_ENTRIES: dict[tuple[str, int], dict[str, tuple[tuple, dict[str, Any]]]] = {}


def _content_folder_signature(folder: Path) -> tuple | None:
    """Identity of every Markdown file in one folder, or None if unreadable.

    Parsing is what costs; stat'ing is not. The signature covers creation,
    deletion, rewriting and atomic replacement, so an external editor is
    picked up just as reliably as Werkstatt's own writes.
    """
    try:
        entries = []
        with os.scandir(folder) as scan:
            for entry in scan:
                if not entry.name.endswith('.md'):
                    continue
                if not entry.is_file(follow_symlinks=False):
                    continue
                info = entry.stat(follow_symlinks=False)
                entries.append((entry.name, info.st_mtime_ns, info.st_ctime_ns, info.st_size, info.st_ino))
        return tuple(sorted(entries))
    except OSError:
        return None


def _detach_entry(item: dict[str, Any]) -> dict[str, Any]:
    # A copy of the same shape: a page has no tags and gets none (before, a page read from the cache had an empty
    # list that a freshly read one lacked).
    copied = dict(item)
    if 'tags' in copied:
        copied['tags'] = list(copied.get('tags') or [])
    return copied


def _detach_content(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Hand out records callers may edit without corrupting the cached ones."""
    return [_detach_entry(item) for item in items]


def _cached_content(folder: Path, marker: int, files: Callable[[], list[Path]], read: Callable[[Path], dict[str, Any]],
                    order: Callable[[list[dict[str, Any]]], list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """The entries of a folder: ``files`` lists them, ``read`` makes one entry
    of one file, ``order`` sorts them. ``marker`` is what else the entries
    depend on (the reading speed of posts); another marker is another cache.
    A file the signature does not name - a link called x.md - is read every
    time, as before."""
    signature = _content_folder_signature(folder)
    if signature is None:
        return order([read(file) for file in files()])
    key = (str(folder), marker)
    with _CONTENT_CACHE_LOCK:
        cached = _CONTENT_CACHE.get(key)
        if cached is not None and cached[0] == signature:
            return _detach_content(cached[1])
        known = dict(_CONTENT_FILE_ENTRIES.get(key) or {})
    identity = {entry[0]: entry for entry in signature}
    items: list[dict[str, Any]] = []
    stamps: dict[int, tuple] = {}
    for file in files():
        stamp = identity.get(file.name)
        kept = known.get(file.name)
        item = _detach_entry(kept[1]) if stamp is not None and kept is not None and kept[0] == stamp else read(file)
        if stamp is not None:
            stamps[id(item)] = stamp
        items.append(item)
    items = order(items)
    with _CONTENT_CACHE_LOCK:
        if _content_folder_signature(folder) == signature:
            if len(_CONTENT_CACHE) >= _CONTENT_CACHE_MAX_FOLDERS and key not in _CONTENT_CACHE:
                dropped = next(iter(_CONTENT_CACHE))
                _CONTENT_CACHE.pop(dropped, None)
                _CONTENT_FILE_ENTRIES.pop(dropped, None)
            stored = [(stamps.get(id(item)), _detach_entry(item)) for item in items]
            _CONTENT_CACHE[key] = (signature, [entry for _stamp, entry in stored])
            _CONTENT_FILE_ENTRIES[key] = {entry['file']: (stamp, entry) for stamp, entry in stored if stamp is not None and entry.get('file')}
    return items
