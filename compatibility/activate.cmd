@echo off
set "PYTHONUTF8=1"
set "IDF_TOOLS_PATH=D:\Espressif\tools"
set "LIBEDHOC_PATH=D:/Espressif/libedhoc"
call D:\Espressif\esp-idf-v6.1.1\export.bat
if errorlevel 1 exit /b 1
if not defined IDF_PYTHON_ENV_PATH exit /b 1
set "PATH=%IDF_TOOLS_PATH%\tools\qemu-xtensa\esp_develop_9.2.2_20260417\qemu\bin;%PATH%"
