@echo off
setlocal
set "GE_PY=python"
python -I -B -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 goto install
set "GE_PY=py -3"
py -3 -I -B -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 goto install
echo Python 3.11+ required. Download from https://www.python.org/downloads/windows/
set "RC=1"
goto done
:install
%GE_PY% -I -B "%~dp0setup_ge.py" %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" goto done
if not "%~1"=="" goto done
%GE_PY% -I -B "%~dp0doctor.py"
set "RC=%ERRORLEVEL%"
echo See the environment report above. Setup has finished.
:done
if "%~1"=="" pause
exit /b %RC%
