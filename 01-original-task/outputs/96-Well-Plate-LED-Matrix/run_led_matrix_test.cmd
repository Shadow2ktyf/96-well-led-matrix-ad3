@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "SCRIPT=%SCRIPT_DIR%led_matrix_test.py"

where py >nul 2>nul
if not errorlevel 1 goto run_py

where python >nul 2>nul
if not errorlevel 1 goto run_python

echo ERROR: Python 3 was not found. Install Python 3, then run this launcher again.
exit /b 1

:run_py
py -3 "%SCRIPT%" %*
exit /b %errorlevel%

:run_python
python "%SCRIPT%" %*
exit /b %errorlevel%
