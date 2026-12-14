@echo off
cd /d "%~dp0"
python digdug.py --demo-sequence 1 %*
if errorlevel 1 pause
