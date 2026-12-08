@echo off
setlocal
if exist "%LOCALAPPDATA%\Programs\KeyboardStatistics\KeyboardStatistics.exe" (
  start "" "%LOCALAPPDATA%\Programs\KeyboardStatistics\KeyboardStatistics.exe"
  exit /b
)
pushd "%~dp0web" || exit /b 1

where pythonw.exe >nul 2>nul
if not errorlevel 1 (
  start "" pythonw.exe -B recorder.py
  popd
  exit /b
)

where python.exe >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 or newer is required.
  pause
  popd
  exit /b 1
)

python -B recorder.py
if errorlevel 1 pause
popd
