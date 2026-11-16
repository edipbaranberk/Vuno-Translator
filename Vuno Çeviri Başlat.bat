@echo off
cd /d "%~dp0"
set "INSTALLED=%LOCALAPPDATA%\Programs\Vuno Çeviri\VunoCeviri.exe"
set "BUILT=%~dp0dist\VunoCeviri\VunoCeviri.exe"
if exist "%INSTALLED%" (
  start "" "%INSTALLED%"
  exit /b 0
)
if exist "%BUILT%" (
  start "" "%BUILT%"
  exit /b 0
)
echo Kurulum veya derlenmis program yok. Once "Build Al ve Guncelle.bat" calistir.
pause
