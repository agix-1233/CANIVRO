@echo off
cd /d "%~dp0"
Canivro.exe --open
if errorlevel 1 pause
