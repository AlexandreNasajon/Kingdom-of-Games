@echo off
echo Installing dependencies...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo Failed to install dependencies. Please ensure pip is installed and in your PATH.
    pause
    exit /b %errorlevel%
)

echo Starting Kingdom of Games CLI...
python play_cli.py
pause
