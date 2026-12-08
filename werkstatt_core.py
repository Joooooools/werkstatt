# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Compatibility facade for Werkstatt's modular core.

New code should import from ``werkstatt_lib`` modules. Existing callers may continue
using ``werkstatt_core`` during the compatibility window.
"""
from __future__ import annotations

import importlib
import sys
import types

from werkstatt_lib._architecture import IMPLEMENTATION_MODULES, NAME_OWNER, SHARED_EXTERNAL_NAMES

_MODULES = {name: importlib.import_module(f"werkstatt_lib.{name}") for name in IMPLEMENTATION_MODULES}
_MISSING = object()
# Values replaced through the facade, so a removal can put the owner module back
# the way it was instead of deleting the name from it.
_PATCHED: dict[str, list] = {}


class _CompatibilityModule(types.ModuleType):
    """Resolve compatibility names on the owner module instead of copying them.

    Copying at import time froze mutable process state: a later assignment inside
    the owning module left the facade reporting the value it happened to have
    while the package was first imported. Resolving on access keeps the facade a
    view of the owner rather than a stale snapshot of it.
    """

    def _owners(self, name: str) -> list:
        owner = NAME_OWNER.get(name)
        if owner is not None:
            return [_MODULES[owner]]
        if name in SHARED_EXTERNAL_NAMES:
            # A shared helper lives in several modules at once, and patching it
            # has to reach all of them - hitting only the first one silently left
            # the rest running the original.
            return [module for module in _MODULES.values() if hasattr(module, name)]
        return []

    def __getattr__(self, name: str):
        owners = self._owners(name) if not name.startswith("__") else []
        if owners:
            return getattr(owners[0], name)
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    def __setattr__(self, name: str, value) -> None:
        owners = self._owners(name)
        if not owners:
            super().__setattr__(name, value)
            return
        _PATCHED.setdefault(name, []).append([(module, getattr(module, name, _MISSING)) for module in owners])
        for module in owners:
            setattr(module, name, value)

    def __delattr__(self, name: str) -> None:
        owners = self._owners(name)
        if not owners:
            super().__delattr__(name)
            return
        stack = _PATCHED.get(name) or []
        previous = stack.pop() if stack else [(module, _MISSING) for module in owners]
        for module, value in previous:
            if value is _MISSING:
                if hasattr(module, name):
                    delattr(module, name)
            else:
                setattr(module, name, value)

    def __dir__(self) -> list:
        return sorted(set(super().__dir__()) | set(NAME_OWNER) | set(SHARED_EXTERNAL_NAMES))


sys.modules[__name__].__class__ = _CompatibilityModule
__all__ = sorted(name for name in NAME_OWNER if not name.startswith("_"))
