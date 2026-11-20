@echo off
setlocal
cd /d "%~dp0"

if exist "dist\lb\lb.exe" (
  "dist\lb\lb.exe" start
  goto :end
)

where py >nul 2>nul
if errorlevel 1 (
  echo.
  echo Python launcher "py" was not found.
  echo Install Python 3.12 from https://www.python.org/downloads/
  echo and make sure "Add python.exe to PATH" is checked.
  goto :fail
)

if exist "src\ledbetter\__init__.py" set PYTHONPATH=%CD%\src

py -3.12 -c "import fastapi, rdflib, pyshacl, owlrl, jinja2" >nul 2>nul
if errorlevel 1 (
  echo.
  echo Dependencies are missing. Install them once with:
  echo     py -3.12 -m pip install -e .
  goto :fail
)

py -3.12 -m ledbetter start
goto :end

:fail
echo.
pause
exit /b 1

:end
pause
exit /b 0
