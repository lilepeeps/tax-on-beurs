@echo off
echo Belgian Tax Form Automation - Playwright Demo
echo =============================================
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

echo Select demo option:
echo 1. Run single transaction demo (Transaction #1)
echo 2. Run single transaction demo (Transaction #2) 
echo 3. Run single transaction demo (Transaction #3)
echo 4. Run all transactions demo
echo 5. Run in headless mode (no browser window)
echo.

set /p choice=Enter your choice (1-5): 

if "%choice%"=="1" (
    echo Running demo for Transaction #1...
    python playwright_demo.py --transaction 1
) else if "%choice%"=="2" (
    echo Running demo for Transaction #2...
    python playwright_demo.py --transaction 2
) else if "%choice%"=="3" (
    echo Running demo for Transaction #3...
    python playwright_demo.py --transaction 3
) else if "%choice%"=="4" (
    echo Running demo for all transactions...
    python playwright_demo.py --all
) else if "%choice%"=="5" (
    echo Running demo in headless mode...
    python playwright_demo.py --all --headless
) else (
    echo Invalid choice. Please run the script again.
    pause
    exit /b 1
)

echo.
echo Demo completed! Check the 'screenshots' folder for captured images.
echo.
pause