@echo off
setlocal
cd /d "%~dp0"
python "%~dp0install.py" check
if errorlevel 1 echo Operation failed. Please read the message above.
pause
