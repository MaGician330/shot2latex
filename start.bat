@echo off
setlocal
cd /d "%~dp0"

rem Keep every cache inside the project folder.
set "CACHE_ROOT=%CD%\models"
set "HF_HOME=%CACHE_ROOT%"
set "HF_HUB_CACHE=%CACHE_ROOT%"
set "HUGGINGFACE_HUB_CACHE=%CACHE_ROOT%"
set "TORCH_HOME=%CACHE_ROOT%"
set "PIP_CACHE_DIR=%CD%\.pip-cache"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

if not exist "%CACHE_ROOT%" mkdir "%CACHE_ROOT%"

if exist ".venv\Scripts\python.exe" goto run_server

echo [1/2] Creating virtual environment .venv
py -3.11 -m venv .venv 2>nul
if exist ".venv\Scripts\python.exe" goto install_deps
python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto venv_error

:install_deps
echo [2/2] Installing dependencies from Tsinghua PyPI mirror
".venv\Scripts\python.exe" -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple
".venv\Scripts\python.exe" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 goto pip_error

:run_server
start /b cmd /c "ping -n 6 127.0.0.1 >nul & start http://127.0.0.1:8000"

echo.
echo shot2latex v0.0.1 - http://127.0.0.1:8000
echo First run may take a few seconds to load the local model.
echo Press Ctrl+C to stop the server.
echo.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
echo.
echo Server stopped.
pause
exit /b 0

:venv_error
echo.
echo [ERROR] Cannot create .venv. Install Python 3.11 first.
pause
exit /b 1

:pip_error
echo.
echo [ERROR] Dependency install failed. See the log above.
pause
exit /b 1
