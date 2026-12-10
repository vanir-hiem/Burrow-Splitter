@echo off
REM Splits everything in "input" into stems in "stems". Double-click to run.
cd /d "%~dp0"
.venv\Scripts\python.exe burrow_splitter.py %*
start "" stems
pause
