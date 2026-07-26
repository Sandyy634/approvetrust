@echo off
setlocal
set "ROOT=%~dp0.."
cd /d "%ROOT%\backend"
call ".venv\Scripts\activate"
pytest -q
endlocal
