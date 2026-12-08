@echo off
REM SPDX-License-Identifier: AGPL-3.0-only
REM Werkstatt - (c) 2026 Jools - https://kjojo.de
REM GNU AGPL v3 with additional terms under section 7, see LICENSE
setlocal
cd /d "%~dp0" || (
  echo Werkstatt-Ordner konnte nicht geoeffnet werden. / Werkstatt folder could not be opened.
  pause
  exit /b 1
)
set "PYTHON_CMD="
where py >nul 2>nul && py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul && set "PYTHON_CMD=py -3"
if not defined PYTHON_CMD where python >nul 2>nul && python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul && set "PYTHON_CMD=python"
if not defined PYTHON_CMD (
  echo Python 3.12+ wurde nicht gefunden. / Python 3.12+ was not found.
  pause
  exit /b 1
)
%PYTHON_CMD% -u werkstatt.py %*
set "EXITCODE=%ERRORLEVEL%"
if not "%EXITCODE%"=="0" pause
exit /b %EXITCODE%
