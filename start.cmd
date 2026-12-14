@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0LinguaVideo"
title Shengdu - Local video translation
if not exist "runtime\Scripts\python.exe" goto setup
if not exist "models\voices.npz" goto setup
"runtime\Scripts\python.exe" -X utf8 launch.py %*
if errorlevel 1 pause
exit /b
:setup
echo 请先在声渡根目录双击 install.cmd 完成安装。
pause
exit /b 1
