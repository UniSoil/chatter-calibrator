@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 1) Если рядом лежит готовая программа — запускаем её, Python не нужен.
if exist "chatter-calibrator.exe" (
  start "" "chatter-calibrator.exe"
  exit /b 0
)

rem 2) Иначе запускаем через Python.
if not exist "gui.pyw" (
  echo Не найден ни chatter-calibrator.exe, ни gui.pyw.
  echo Распакуй архив целиком, а не отдельный файл.
  pause
  exit /b 1
)

set "PY="
for %%P in (pythonw.exe) do if not defined PY set "PY=%%~$PATH:P"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python310\pythonw.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python310\pythonw.exe"

if defined PY (
  start "" "%PY%" "%~dp0gui.pyw"
  exit /b 0
)

echo.
echo Python не найден. Возьми архив с exe на странице Releases или поставь Python 3.9+:
echo   https://www.python.org/downloads/windows/
echo.
pause
exit /b 1
