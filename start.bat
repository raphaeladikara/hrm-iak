@echo off
rem Menyalakan dashboard dan API HRM, lalu membukanya ke internet lewat ngrok.
rem Alamat publik muncul di baris "Forwarding". Tutup jendela ini (atau Ctrl+C) untuk mematikan.
rem Belum punya ngrok? Pakai start-lokal.bat.
cd /d "%~dp0api"
powershell -NoProfile -ExecutionPolicy Bypass -File jalankan.ps1 -Buka %*
pause
