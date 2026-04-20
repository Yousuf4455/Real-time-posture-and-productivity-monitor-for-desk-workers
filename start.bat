@echo off
title OfficeAssistant
cd /d "%~dp0"

:: Sistemdeki Python'u bul (sabit yol kullanma)
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo HATA: Python bulunamadi.
    echo Python yuklu degil veya PATH'e eklenmemis.
    echo Python indirmek icin: https://www.python.org/downloads/
    pause
    exit /b 1
)

:: Gerekli kutuphane var mi kontrol et
python -c "import cv2, mediapipe, winotify" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Eksik kutuphaneler kuruluyor...
    pip install -r requirements.txt
    echo.
)

echo OfficeAssistant baslatiliyor...
echo.
python prototype.py

if %ERRORLEVEL% neq 0 (
    echo.
    echo HATA: Program beklenmedik sekilde kapandi.
    pause
)
