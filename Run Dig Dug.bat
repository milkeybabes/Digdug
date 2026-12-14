@echo off
cd /d "%~dp0"
python digdug.py %*
if errorlevel 1 pause
