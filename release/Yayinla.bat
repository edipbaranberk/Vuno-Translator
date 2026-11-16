@echo off
chcp 65001 >nul
title Vuno Ceviri - Yayinla
echo Vuno Ceviri yayinlama sihirbazi basliyor...
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0publish.ps1"
echo.
pause
