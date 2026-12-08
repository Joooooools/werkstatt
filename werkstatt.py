#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Werkstatt local-studio entry point and compatibility facade."""
from __future__ import annotations

import importlib
import json
import sys
import types
from pathlib import Path

# Keep the portable project folder free of interpreter artefacts. This must be
# set before importing werkstatt_lib/werkstatt_server.
sys.dont_write_bytecode = True

BOOT_PROJECT = Path(__file__).resolve().parent
MIN_PYTHON = (3, 12)


def _bootstrap_language_preflight() -> str:
    try:
        data = json.loads((BOOT_PROJECT / "site.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError, RecursionError):
        return "en"
    if not isinstance(data, dict):
        return "en"
    return "de" if str(data.get("studio_language") or "").strip().lower() == "de" else "en"


def _pre_t(de: str, en: str) -> str:
    return de if _bootstrap_language_preflight() == "de" else en


if sys.version_info < MIN_PYTHON:
    print(_pre_t("Werkstatt benötigt Python 3.12 oder neuer.", "Werkstatt requires Python 3.12 or newer."))
    print(_pre_t(f"Gefunden wurde Python {sys.version.split()[0]}.", f"Found Python {sys.version.split()[0]}."))
    print(_pre_t(
        "Bitte installiere ein aktuelles Python und starte Werkstatt erneut.",
        "Please install a current Python and start Werkstatt again.",
    ))
    raise SystemExit(2)

from werkstatt_server._architecture import IMPLEMENTATION_MODULES, NAME_OWNER, SHARED_EXTERNAL_NAMES

_MODULES = {name: importlib.import_module(f"werkstatt_server.{name}") for name in IMPLEMENTATION_MODULES}
_MISSING = object()
# Values replaced through the facade, so a removal can put the owner module back
# the way it was instead of deleting the name from it.
_PATCHED: dict[str, list] = {}


class _CompatibilityModule(types.ModuleType):
    """Resolve compatibility names on the owner module instead of copying them.

    Copying at import time froze mutable process state: after ``main()`` applied
    ``--port``, the facade still reported the default port, and a recorded
    shutdown reason never reached it at all. Resolving on access keeps the facade
    a view of the owner rather than a stale snapshot of it.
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


# The preflight above runs before werkstatt_server can be imported, so it defines
# its own copies of these names. Once bootstrap owns them, the local copies would
# shadow the owner and report a stale value; drop them so the facade resolves
# through _CompatibilityModule like every other compatibility name.
for _preflight_name in ("BOOT_PROJECT", "MIN_PYTHON", "_pre_t"):
    globals().pop(_preflight_name, None)
del _preflight_name

sys.modules[__name__].__class__ = _CompatibilityModule

if __name__ == "__main__":
    from werkstatt_server.cli import main

    raise SystemExit(main())
