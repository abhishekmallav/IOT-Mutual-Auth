@echo off
setlocal
cd /d "%~dp0"
call v11\activate.cmd
if errorlevel 1 goto error
python dashboard\live.py --open %*
if not errorlevel 1 exit /b 0
:error
echo Could not start live view. Check TESTING.md and the messages above.
pause
exit /b 1
