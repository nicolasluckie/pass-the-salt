@echo off
REM Pass the Salt (Windows wrapper)
REM Ensures Python is available and runs pts.py with given args.

setlocal enabledelayedexpansion

REM Resolve script directory
set SCRIPT_DIR=%~dp0

REM Try py launcher first (Windows Python launcher)
where py >nul 2>nul
if %ERRORLEVEL%==0 (
    py -3 "%SCRIPT_DIR%pts.py" %*
    goto :eof
)

REM Fallback to python
where python >nul 2>nul
if %ERRORLEVEL%==0 (
    python "%SCRIPT_DIR%pts.py" %*
    goto :eof
)

REM Fallback to python3
where python3 >nul 2>nul
if %ERRORLEVEL%==0 (
    python3 "%SCRIPT_DIR%pts.py" %*
    goto :eof
)

echo Python not found. Please install Python 3 and ensure it is on PATH.
exit /b 1
