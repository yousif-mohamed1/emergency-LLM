@echo off
setlocal
pushd "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -X utf8 launch.py --open
) else (
  py -3 -X utf8 launch.py --open
)
if errorlevel 1 pause
popd
