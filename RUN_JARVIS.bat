@echo off
setlocal
set "JARVIS_HOME=D:\JARVIS AI"
if not exist "%JARVIS_HOME%" mkdir "%JARVIS_HOME%"
if not exist "%JARVIS_HOME%\data" mkdir "%JARVIS_HOME%\data"
if not exist "%JARVIS_HOME%\plugins" mkdir "%JARVIS_HOME%\plugins"
if not exist "%JARVIS_HOME%\logs" mkdir "%JARVIS_HOME%\logs"
cd /d "%~dp0"
start "JARVIS Live Updater" /min py -3.12 github_updater.py
py -3.12 main.py
if errorlevel 1 (
  echo.
  echo JARVIS could not start. Check Python 3.12 and Tkinter.
  pause
)
