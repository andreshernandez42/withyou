@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python scripts\install.py --open
) else (
 py -3 scripts\install.py --open
)
if errorlevel 1 pause
