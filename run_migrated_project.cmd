@echo off
setlocal EnableExtensions

rem Keep the migration package's checked-in bytecode caches untouched on
rem future runs. Python will execute the source files directly as needed.
set "PYTHONDONTWRITEBYTECODE=1"

set "PACKAGE_ROOT=%~dp0"
set "CONTROLLER_DIR=%PACKAGE_ROOT%01-original-task\outputs\96-Well-Plate-LED-Matrix"
set "CONTINUATION_DIR=%PACKAGE_ROOT%02-continuation-task"
set "PYTHON_EXE="
set "PYTHON_ARGS="

if defined AD3_PYTHON if exist "%AD3_PYTHON%" (
    set "PYTHON_EXE=%AD3_PYTHON%"
    goto python_found
)

where py >nul 2>nul
if not errorlevel 1 (
    set "PYTHON_EXE=py"
    set "PYTHON_ARGS=-3"
    goto python_found
)

where python >nul 2>nul
if not errorlevel 1 (
    set "PYTHON_EXE=python"
    goto python_found
)

set "CODEX_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%CODEX_PYTHON%" (
    set "PYTHON_EXE=%CODEX_PYTHON%"
    goto python_found
)

echo ERROR: Python 3 was not found.
echo Install Python 3, or set AD3_PYTHON to the full path of python.exe.
exit /b 1

:python_found
if "%~1"=="" goto usage
if /i "%~1"=="check" goto check
if /i "%~1"=="detect" goto detect
if /i "%~1"=="diagnostic" goto diagnostic
if /i "%~1"=="gate" goto gate
if /i "%~1"=="help" goto usage
if /i "%~1"=="--help" goto usage

echo ERROR: Unknown command "%~1".
goto usage_error

:check
echo Using Python:
"%PYTHON_EXE%" %PYTHON_ARGS% --version
if errorlevel 1 exit /b %errorlevel%

echo.
echo Running original controller tests...
pushd "%CONTROLLER_DIR%"
"%PYTHON_EXE%" %PYTHON_ARGS% -m unittest -v
set "RESULT=%errorlevel%"
popd
if not "%RESULT%"=="0" exit /b %RESULT%

echo.
echo Running continuation tests...
pushd "%CONTINUATION_DIR%"
"%PYTHON_EXE%" %PYTHON_ARGS% -m unittest -v
set "RESULT=%errorlevel%"
popd
if not "%RESULT%"=="0" exit /b %RESULT%

echo.
echo PASS: all software-only tests passed.
exit /b 0

:detect
"%PYTHON_EXE%" %PYTHON_ARGS% "%CONTROLLER_DIR%\led_matrix_test.py" --detect
exit /b %errorlevel%

:diagnostic
shift
"%PYTHON_EXE%" %PYTHON_ARGS% "%CONTINUATION_DIR%\ad3_power_only_diagnostic.py" %1 %2 %3 %4 %5 %6 %7 %8 %9
exit /b %errorlevel%

:gate
shift
"%PYTHON_EXE%" %PYTHON_ARGS% "%CONTINUATION_DIR%\ad3_led_bringup_gate.py" %1 %2 %3 %4 %5 %6 %7 %8 %9
exit /b %errorlevel%

:usage
echo 96-well LED matrix migrated-project launcher
echo.
echo Usage:
echo   %~nx0 check
echo   %~nx0 detect
echo   %~nx0 diagnostic [diagnostic arguments]
echo   %~nx0 gate [gate arguments]
echo.
echo Safe migration verification:
echo   %~nx0 check
echo   %~nx0 detect
echo.
echo Hardware actions remain subject to CURRENT_STATE.md and the confirmation
echo gates implemented by the diagnostic and gate programs.
exit /b 0

:usage_error
call :usage
exit /b 2
