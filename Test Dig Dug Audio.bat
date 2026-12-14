@echo off
cd /d "%~dp0"
python digdug.py --audio-test %*
pause
