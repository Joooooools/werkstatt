#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
from __future__ import annotations

import sys

MIN_PYTHON = (3, 12)
# Nothing from the product may be imported above this: on an older interpreter
# that import fails first, and the user sees an import error instead of the one
# sentence naming the Python version Werkstatt needs.
if sys.version_info < MIN_PYTHON:
    found = sys.version.split()[0]
    print("Werkstatt benötigt Python 3.12 oder neuer.")
    print("Werkstatt requires Python 3.12 or newer.")
    print(f"Gefunden / Found: Python {found}")
    raise SystemExit(2)

import argparse
from pathlib import Path

from werkstatt_lib.api import ProjectStateError, read_site_config, _, set_backend_language, build_site


def main(argv: list[str] | None = None) -> int:
    """Build the public site from the command line.

    A damaged project state, an unreadable build file or a missing permission
    is an expected outcome here, not a defect: each one already carries a
    translated sentence naming the file and, where there is one, the way out.
    Letting those escape as a traceback buries exactly that sentence under
    frames the user cannot act on, and it makes the command line behave
    differently from the studio, which reports the very same errors as plain
    text. Unexpected exceptions still surface with their traceback.
    """
    parser = argparse.ArgumentParser(
        prog="build.py",
        description="Build the local Werkstatt project into the public folder.",
    )
    parser.parse_args(argv)
    project = Path(__file__).resolve().parent
    try:
        config = read_site_config(project)
        set_backend_language(config.get("studio_language"))
        result = build_site(project)
    except (ProjectStateError, ValueError) as exc:
        print(_("Build failed:") + f" {exc}")
        return 2
    except OSError as exc:
        print(_("Build failed:") + f" {exc.strerror or exc}")
        print(_("Check the project folder permissions and start Werkstatt again."))
        return 2
    if result["count"] == 1:
        print(_("Done: 1 post built to {public}.").format(public=result["public"]))
    else:
        print(
            _("Done: {count} posts built to {public}.").format(
                count=result["count"],
                public=result["public"],
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
