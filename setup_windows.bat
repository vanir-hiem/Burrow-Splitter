@echo off
REM One-time setup for Windows. Double-click this file.
cd /d "%~dp0"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul || (
  echo Installing uv ^(Python manager^)...
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
)
uv venv --python 3.12 .venv || goto :fail
REM --torch-backend auto picks the NVIDIA (CUDA) build if you have an NVIDIA card
uv pip install --python .venv --torch-backend auto -r requirements.txt || goto :fail
echo.
echo Setup done. Drop tracks in the "input" folder, then double-click run_windows.bat.
pause
exit /b 0
:fail
echo Setup failed. Copy the text above and send it to Claude.
pause
exit /b 1
