@echo off
rem Menyalakan dashboard dan API HRM hanya untuk laptop ini (tanpa ngrok), lalu membuka browser.
rem Tutup jendela ini (atau Ctrl+C) untuk mematikan.
cd /d "%~dp0api"
powershell -NoProfile -ExecutionPolicy Bypass -File jalankan.ps1 -Lokal -Buka %*
pause
