@echo off
setlocal

set ROOT=%~dp0..
echo === Backend ===
python -m venv "%ROOT%\backend\.venv"
call "%ROOT%\backend\.venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r "%ROOT%\backend\requirements.txt"

echo === Frontend ===
pushd "%ROOT%\frontend"
call npm install
popd

echo === Seeding demo data ===
pushd "%ROOT%\backend"
python seed.py
popd

echo.
echo Setup complete. Run scripts\run-dev.bat to launch both servers.
endlocal
