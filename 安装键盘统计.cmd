@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0安装键盘统计.ps1"
if errorlevel 1 pause
