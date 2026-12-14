@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0LinguaVideo"
if not exist "runtime\Scripts\python.exe" exit /b 0
"runtime\Scripts\python.exe" -X utf8 launch.py --stop
if errorlevel 1 pause
