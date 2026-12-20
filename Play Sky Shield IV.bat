@echo off
cd /d "%~dp0"
python sky_shield_4.py
if errorlevel 1 pause
