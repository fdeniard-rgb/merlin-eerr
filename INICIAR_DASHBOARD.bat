@echo off
title Merlin Dashboard - ASES Consulting
echo.
echo  ============================================
echo   Merlin Dashboard / ASES Consulting SA
echo  ============================================
echo.
echo  Iniciando servidor local...
echo  El dashboard se abrira automaticamente.
echo  Presiona Ctrl+C para detener el servidor.
echo.
cd /d "%~dp0dashboard"
python server.py
pause
