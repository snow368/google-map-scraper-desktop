@echo off
setlocal
cd /d "%~dp0"

echo Checking Python...
where python >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python not found in PATH.
  pause
  exit /b 1
)

echo Starting Chrome in remote debugging mode (9222)...
where chrome >nul 2>nul
if not errorlevel 1 (
  start "" chrome --remote-debugging-port=9222
) else (
  if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" (
    start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
  ) else if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" (
    start "" "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
  ) else (
    echo WARNING: Chrome not found automatically.
    echo Please start Chrome manually with:
    echo chrome.exe --remote-debugging-port=9222
  )
)

timeout /t 2 /nobreak >nul

echo Launching app...
python app.py

echo.
echo App process ended.
pause
exit /b 0

