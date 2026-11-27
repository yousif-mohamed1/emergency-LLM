@echo off
setlocal
pushd "%~dp0"
echo Creating a Python environment for NAJDA...
py -3 -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 goto failed
echo.
echo Python setup complete. Install and open Ollama, then run:
echo ollama pull qwen3.5:4b
echo.
echo After the model download, double-click Start-NAJDA.cmd.
pause
popd
exit /b 0
:failed
echo Setup failed. Check Python 3.10 or newer and your internet connection.
pause
popd
exit /b 1
