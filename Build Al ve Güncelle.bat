@echo off
chcp 65001 >nul
title Vuno Ceviri - Derleme ve Guncelleme
echo ==============================================
echo   Vuno Ceviri - Derleme ve Guncelleme Araci
echo ==============================================
echo.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0release\local-update.ps1"
echo.
pause
