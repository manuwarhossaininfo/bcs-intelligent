@echo off
cd /d "%~dp0"
echo Starting BCS Smart Sheet Pro (Local PC Mode)...
python -m streamlit run streamlit_app.py
pause
