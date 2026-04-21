@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Checking Python...
where python >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python not found in PATH.
  echo Please install Python from:
  echo https://www.python.org/downloads/windows/
  pause
  exit /b 1
)

echo [2/3] Installing Python dependencies...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo ERROR: Failed to install requirements.
  pause
  exit /b 1
)

echo [3/3] Installing Playwright Chromium...
python -m playwright install chromium
if errorlevel 1 (
  echo ERROR: Failed to install Playwright Chromium.
  pause
  exit /b 1
)

echo.
echo Setup completed successfully.
pause
exit /b 0

