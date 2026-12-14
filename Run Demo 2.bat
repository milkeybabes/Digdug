@echo off
cd /d "%~dp0"
python digdug.py --demo-sequence 2 %*
if errorlevel 1 pause
