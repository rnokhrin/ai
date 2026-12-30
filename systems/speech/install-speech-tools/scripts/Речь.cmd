@echo off
setlocal
cd /d "%~dp0"
py -3.11 -V >nul 2>nul
if errorlevel 1 goto withuv
py -3.11 -X utf8 -B speech.py %*
goto end
:withuv
uv run --no-project --no-python-downloads --python 3.11 python -X utf8 -B speech.py %*
:end
set result=%errorlevel%
if "%~1"=="" pause
exit /b %result%
