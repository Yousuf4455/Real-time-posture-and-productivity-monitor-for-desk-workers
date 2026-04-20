@echo off
title OfficeAssistant
cd /d "%~dp0"

:: ─── Python kontrolü ────────────────────────────────────────────────────────
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo HATA: Python bulunamadi.
    echo Cozum: https://www.python.org/downloads/  adresinden Python yukleyin
    echo        ve "Add Python to PATH" secenegini isaretleyin.
    pause
    exit /b 1
)

:: ─── Sanal ortam (venv) ─────────────────────────────────────────────────────
if exist "venv\Scripts\activate.bat" (
    echo [*] Sanal ortam bulundu, aktif ediliyor...
    call venv\Scripts\activate.bat
) else (
    echo [*] Sanal ortam bulunamadi, olusturuluyor...
    python -m venv venv
    if %ERRORLEVEL% neq 0 (
        echo HATA: Sanal ortam olusturulamadi.
        pause
        exit /b 1
    )
    call venv\Scripts\activate.bat
    echo [*] Bagimliliklar yukleniyor (ilk calistirmada uzun surebilir)...
    pip install --upgrade pip -q
    pip install -r requariments.txt
    if %ERRORLEVEL% neq 0 (
        echo HATA: Bagimliliklar yuklenemedi.
        pause
        exit /b 1
    )
    echo [OK] Bagimliliklar yuklendi.
)

:: ─── Uygulamayı başlat ──────────────────────────────────────────────────────
echo.
echo OfficeAssistant baslatiliyor...
echo Q - Cikis + Rapor  |  R - Yeniden Kalibrasyon
echo.
python prototype.py

:: ─── Çıkış sonrası hata kontrolü ───────────────────────────────────────────
if %ERRORLEVEL% neq 0 (
    echo.
    echo HATA: Program beklenmedik sekilde kapandi. (Kod: %ERRORLEVEL%)
    pause
)