@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist ".venv\Scripts\python.exe" goto ready
where py >nul 2>&1
if errorlevel 1 goto pythonpath
py -3 -m venv .venv
if errorlevel 1 goto failed
goto ready
:pythonpath
python -m venv .venv
if errorlevel 1 goto failed
:ready
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import sys; assert sys.version_info >= (3,10)"
if errorlevel 1 goto failed
"%PY%" -m pip show exdrag >nul 2>&1
if not errorlevel 1 goto study
"%PY%" -m pip install -e .
if errorlevel 1 goto failed
:study
"%PY%" -m examples.atr42_matrix
if errorlevel 1 goto failed
start "" "results\atr42_matrix\index.html"
popd
exit /b 0
:failed
echo Check Python 3.10 or later, the package index connection and the error above.
pause
popd
exit /b 1
