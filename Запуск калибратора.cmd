@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

rem 1) Готовая программа рядом — запускаем её, Python не нужен.
if exist "chatter-calibrator.exe" (
  start "" "chatter-calibrator.exe"
  exit /b 0
)

if not exist "gui.pyw" goto :nofiles

rem 2) Ищем Python, у которого есть tkinter (без него окно не построить).
set "PY="
call :check "%LOCALAPPDATA%\Programs\Python\Python314"
call :check "%LOCALAPPDATA%\Programs\Python\Python313"
call :check "%LOCALAPPDATA%\Programs\Python\Python312"
call :check "%LOCALAPPDATA%\Programs\Python\Python311"
call :check "%LOCALAPPDATA%\Programs\Python\Python310"
call :check "%LOCALAPPDATA%\Programs\Python\Python39"
call :check "%ProgramFiles%\Python314"
call :check "%ProgramFiles%\Python313"
call :check "%ProgramFiles%\Python312"
call :check "%ProgramFiles%\Python311"
if defined PY goto :run
call :check_path
if defined PY goto :run
goto :nopython

:run
start "" "%PY%" "%~dp0gui.pyw"
exit /b 0

:check
if defined PY exit /b 0
if not exist "%~1\pythonw.exe" exit /b 0
if not exist "%~1\python.exe" exit /b 0
"%~1\python.exe" -c "import tkinter" >nul 2>&1
if errorlevel 1 exit /b 0
set "PY=%~1\pythonw.exe"
exit /b 0

:check_path
for %%P in (pythonw.exe) do set "CAND=%%~$PATH:P"
if not defined CAND exit /b 0
for %%D in ("%CAND%") do set "DIR=%%~dpD"
if not exist "%DIR%python.exe" exit /b 0
"%DIR%python.exe" -c "import tkinter" >nul 2>&1
if errorlevel 1 exit /b 0
set "PY=%CAND%"
exit /b 0

:nopython
echo.
echo Не найден Python с графической библиотекой tkinter.
echo   - проще: возьми архив с готовой программой (chatter-calibrator-windows.zip) на странице Releases
echo   - или поставь Python 3.9+ с https://www.python.org/downloads/windows/
echo     и при установке отметь галочку "Add python.exe to PATH"
echo.
pause
exit /b 1

:nofiles
echo В этой папке нет ни chatter-calibrator.exe, ни gui.pyw.
echo Распакуй архив целиком, а не отдельный файл.
echo.
pause
exit /b 1
