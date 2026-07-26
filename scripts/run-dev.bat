@echo off
setlocal
set ROOT=%~dp0..

start "ApproveTrust Backend" cmd /k "cd /d %ROOT%\backend && .venv\Scripts\activate && python wsgi.py"
start "ApproveTrust Frontend" cmd /k "cd /d %ROOT%\frontend && npm run dev"

echo Two consoles launched.
echo   Backend:  http://localhost:5000
echo   Frontend: http://localhost:5173
endlocal
