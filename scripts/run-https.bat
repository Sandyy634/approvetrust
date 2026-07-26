@echo off
setlocal
set ROOT=%~dp0..
set APPROVETRUST_HTTPS=1

start "ApproveTrust HTTPS" cmd /k "cd /d %ROOT%\backend && .venv\Scripts\activate && set APPROVETRUST_HTTPS=1 && python wsgi.py"
start "ApproveTrust Frontend (HTTPS proxy)" cmd /k "cd /d %ROOT%\frontend && set VITE_API_TARGET=https://127.0.0.1:5443 && npm run dev"

echo HTTPS demo started.
echo   Backend:  https://localhost:5443 (self-signed; accept the browser warning)
echo   Frontend: http://localhost:5173  (proxies /api to backend over TLS)
endlocal
