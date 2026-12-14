@echo off
setlocal
set "RC=1"
set "GE_LANG="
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
if not "%~1"=="" goto install
echo Genesis Evolution 2.2
echo 请选择安装语言 / Select an installation language
echo   1. 简体中文
echo   2. English
echo   3. 取消 / Cancel
choice /c 123 /n /m "[1/2/3] "
if errorlevel 4 goto done
if errorlevel 3 goto cancel
if errorlevel 2 goto english
if not errorlevel 1 goto cancel
set "GE_LANG=--lang zh"
goto install
:english
set "GE_LANG=--lang en"
:install
%GE_PY% -I -B "%~dp0setup_ge.py" %GE_LANG% %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" goto done
if not "%~1"=="" goto done
%GE_PY% -I -B "%~dp0doctor.py"
set "RC=%ERRORLEVEL%"
:done
if "%~1"=="" pause
goto restore
:cancel
set "RC=0"
:restore
if defined GE_CP chcp %GE_CP% >nul
exit /b %RC%
