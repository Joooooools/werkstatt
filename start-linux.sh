#!/usr/bin/env sh
# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
set -eu
cd "$(dirname "$0")" || exit 1

install_desktop_icon() {
  icon_source="$PWD/werkstatt-ui/werkstatt-favicon.png"
  data_home="${XDG_DATA_HOME:-${HOME:+$HOME/.local/share}}"
  [ -f "$icon_source" ] || return 0
  [ -n "$data_home" ] || return 0
  icon_dir="$data_home/icons/hicolor/64x64/apps"
  if mkdir -p "$icon_dir" 2>/dev/null && cp "$icon_source" "$icon_dir/werkstatt-local-cms.png" 2>/dev/null; then
    :
  fi
}

install_desktop_icon

find_supported_python() {
  for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 \
      && "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)' >/dev/null 2>&1; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

if PYTHON_CMD=$(find_supported_python); then
  :
else
  echo "Python 3.12+ wurde nicht gefunden. / Python 3.12+ was not found."
  echo "Bitte Python 3.12 oder neuer über deine Distribution oder python.org installieren."
  echo "Install Python 3.12 or newer using your distribution or python.org."
  exit 1
fi

exec "$PYTHON_CMD" -u werkstatt.py "$@"
