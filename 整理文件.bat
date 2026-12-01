@echo off
setlocal
title File Organizer by Type

python -c "import sys;raise SystemExit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul
if errorlevel 1 goto try_py

python "%~dp0organize.py" --apply --dedupe --interactive "%~1"
goto done

:try_py
py -c "import sys;raise SystemExit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul
if errorlevel 1 goto no_python
py "%~dp0organize.py" --apply --dedupe --interactive "%~1"
goto done

:no_python
echo Python 3.8+ was not found in PATH.
echo Install Python from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" during setup.
pause
exit /b 1

:done
echo.
pause
exit /b 0
