@echo off
set "PYTHONUTF8=1"
set "IDF_TOOLS_PATH=D:\Espressif\tools"
call D:\Espressif\esp-idf-v6.1.1\export.bat
if errorlevel 1 exit /b 1
if not defined IDF_PYTHON_ENV_PATH exit /b 1
