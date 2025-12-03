@echo off
echo Multi-Window Playwright Demo - Belgian Tax Form Automation
echo ========================================================
echo.

:: Check if virtual environment is activated
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Please activate virtual environment first.
    echo Run: ^& C:/Users/pemaynar/HVECORE/.venv/Scripts/Activate.ps1
    pause
    exit /b 1
)

:: Check if HTTP server is running
curl -s http://localhost:8080 >nul 2>&1
if errorlevel 1 (
    echo ERROR: HTTP server not running on port 8080
    echo Please start the server first with:
    echo cd frontend ^&^& python -m http.server 8080
    pause
    exit /b 1
)

echo This demo shows realistic browser automation with multiple windows:
echo - Source data page (like a real website you can't control)
echo - Destination form page (Belgian tax form)  
echo - Control panel (your automation interface)
echo.
echo Select demo option:
echo 1. Multi-window demo - Transaction #1 (Apple stock)
echo 2. Multi-window demo - Transaction #2 (VWCE ETF)
echo 3. Multi-window demo - Transaction #3 (Tesla stock)
echo 4. Slow motion demo (better for watching)
echo 5. No control panel (just source + destination)
echo 6. Open control panel manually
echo.

set /p choice=Enter your choice (1-6): 

if "%choice%"=="1" (
    echo Running multi-window demo for Transaction #1...
    python playwright_multi_window_demo.py --transaction 1
) else if "%choice%"=="2" (
    echo Running multi-window demo for Transaction #2...
    python playwright_multi_window_demo.py --transaction 2
) else if "%choice%"=="3" (
    echo Running multi-window demo for Transaction #3...
    python playwright_multi_window_demo.py --transaction 3
) else if "%choice%"=="4" (
    echo Running slow motion demo (Transaction #1)...
    python playwright_multi_window_demo.py --transaction 1 --slow
) else if "%choice%"=="5" (
    echo Running demo without control panel...
    python playwright_multi_window_demo.py --transaction 1 --no-control
) else if "%choice%"=="6" (
    echo Opening control panel in browser...
    start http://localhost:8080/test-pages/control-panel.html
    echo Control panel opened! Use this to control automation manually.
    pause
    exit /b 0
) else (
    echo Invalid choice. Please run the script again.
    pause
    exit /b 1
)

echo.
echo Demo completed! Check the 'screenshots' folder for captured images.
echo You can also run the control panel separately with option 6.
echo.
pause