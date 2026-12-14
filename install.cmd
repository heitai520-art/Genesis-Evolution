@echo off
setlocal
set "RC=1"
set "GE_CP="
for /f "tokens=2 delims=:" %%C in ('chcp') do set "GE_CP=%%C"
chcp 65001 >nul
set "GE_PY=python"
python -I -B -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 goto select
set "GE_PY=py -3"
py -3 -I -B -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 goto select
echo 需要 Python 3.11 或更高版本。 Python 3.11+ required.
echo https://www.python.org/downloads/windows/
goto done
:select
if not "%~1"=="" goto explicit
%GE_PY% -I -B "%~dp0setup_ge.py" --interactive
set "RC=%ERRORLEVEL%"
goto done
:explicit
%GE_PY% -I -B "%~dp0setup_ge.py" %*
set "RC=%ERRORLEVEL%"
:done
if "%~1"=="" pause
if defined GE_CP chcp %GE_CP% >nul
exit /b %RC%
