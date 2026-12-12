@echo off
setlocal
cd /d "%~dp0"
python "%~dp0install.py" restore
if errorlevel 1 echo Operation failed. Please read the message above.
pause
