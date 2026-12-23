@echo off
title BPMA Digital Signage Launcher

:: Pindah otomatis ke folder tempat file .bat ini berada
cd /d "%~dp0"

:: Cek apakah server.py ada di folder ini
if not exist "server.py" (
    echo [ERROR] server.py tidak ditemukan di "%~dp0"
    echo Pastikan file ini dijalankan dari folder proyek atau melalui Shortcut.
    pause
    exit /b 1
)

:: Tunggu sebentar agar jaringan & Windows siap saat baru menyala
timeout /t 5 /nobreak >nul

:: Cek apakah server sudah berjalan di port 8000
netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>&1
if errorlevel 1 (
    :: Cari perintah Python yang tersedia
    where python >nul 2>&1
    if not errorlevel 1 (
        start "BPMA Signage Server" /min /D "%~dp0" python server.py
    ) else (
        where py >nul 2>&1
        if not errorlevel 1 (
            start "BPMA Signage Server" /min /D "%~dp0" py server.py
        ) else (
            echo [ERROR] Python tidak ditemukan. Pastikan Python sudah terinstal dan ada di PATH.
            pause
            exit /b 1
        )
    )
)

:: Tunggu sampai port 8000 benar-benar siap (maksimal 20 detik)
set /a TRIES=0
:wait_server
netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 goto server_ready
set /a TRIES+=1
if %TRIES% GEQ 20 (
    echo [ERROR] Server tidak merespons di port 8000 setelah 20 detik.
    pause
    exit /b 1
)
timeout /t 1 /nobreak >nul
goto wait_server

:server_ready
:: Cari lokasi Google Chrome
set "CHROME_EXE="
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" set "CHROME_EXE=C:\Program Files\Google\Chrome\Application\chrome.exe"
if not defined CHROME_EXE if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" set "CHROME_EXE=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
if not defined CHROME_EXE if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" set "CHROME_EXE=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"

if not defined CHROME_EXE (
    echo [ERROR] Google Chrome tidak ditemukan. Membuka di browser default...
    start "" "http://localhost:8000"
    exit /b 0
)

:: Pastikan tidak ada sisa proses Chrome lama yang nyangkut
taskkill /f /im chrome.exe >nul 2>&1
timeout /t 1 /nobreak >nul

:: Buka Chrome dalam mode Kiosk (fullscreen penuh)
start "" "%CHROME_EXE%" ^
  --kiosk ^
  --noerrdialogs ^
  --disable-infobars ^
  --disable-session-crashed-bubble ^
  --disable-restore-session-state ^
  --check-for-update-interval=31536000 ^
  --autoplay-policy=no-user-gesture-required ^
  "http://localhost:8000"
