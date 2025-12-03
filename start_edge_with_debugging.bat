@echo off
echo Closing existing Edge processes...
taskkill /f /im msedge.exe 2>nul

echo Starting Edge with remote debugging enabled...
start "" "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 --user-data-dir="C:\temp\edge-automation" "http://localhost:8081/frontend/test-pages/control-panel.html" "http://localhost:8081/frontend/test-pages/destination-page.html"

echo Edge started with debugging port 9222
echo You can now run the automation!
pause