@echo off
REM Opens the Burrow Splitter window. Double-click to run.
cd /d "%~dp0"
start "" .venv\Scripts\pythonw.exe burrow_splitter_gui.py
