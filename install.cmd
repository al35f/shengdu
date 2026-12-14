@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Shengdu - Setup
py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 goto with_launcher
python -c "import sys;assert sys.version_info[:2]==(3,12)" >nul 2>&1
if not errorlevel 1 goto with_python
echo 需要 Windows x64 版 Python 3.12。请安装 Python 3.12.10 后重试。
echo https://www.python.org/downloads/release/python-31210/
pause
exit /b 1
:with_launcher
py -3.12 -X utf8 install.py %*
goto finish
:with_python
python -X utf8 install.py %*
:finish
set "STATUS=%ERRORLEVEL%"
if not "%STATUS%"=="0" echo 安装未完成，请查看上面的提示。
if not defined SHENGDU_NO_PAUSE pause
exit /b %STATUS%
