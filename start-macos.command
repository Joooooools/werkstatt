#!/usr/bin/env sh
# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
set -eu
cd "$(dirname "$0")" || exit 1

find_supported_python() {
  for candidate in python3 python /opt/homebrew/bin/python3 /usr/local/bin/python3 /opt/local/bin/python3; do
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
  echo "Bitte Python 3.12 oder neuer installieren und Werkstatt erneut starten. / Install Python 3.12 or newer and start Werkstatt again."
  exit 1
fi

exec "$PYTHON_CMD" -u werkstatt.py "$@"
