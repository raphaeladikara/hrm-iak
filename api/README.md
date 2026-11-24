# API HRM TelkoNusa (FastAPI + Supabase + ngrok)

Kerangka API yang menghubungkan HRM dengan CRM, SCM, dan Finance sesuai Blueprint Integrasi.
Penjelasan untuk kelompok lain ada di `../Dokumen/Rancangan Integrasi HRM.pdf` (ringkas) dan
`../Dokumen/Panduan Integrasi HRM.pdf` (rinci).

API dijalankan di laptop salah satu anggota, lalu dibuka ke internet lewat ngrok supaya kelompok
lain bisa memanggilnya. Database tetap di Supabase, jadi data tidak hilang walaupun laptop mati.
Worker pengirim event ikut berjalan di dalam proses API, jadi cukup satu perintah.

## Persiapan (sekali saja)

1. Jalankan `../supabase/01` sampai `05` di SQL Editor Supabase (`06` hanya untuk demo).
2. Salin `.env.example` menjadi `.env`, lalu isi minimal `DATABASE_URL` dan `JWT_SECRET`.
   `DATABASE_URL` diambil dari Supabase > Connect > Transaction pooler (port 6543).
3. Pasang ngrok dan sambungkan ke akun gratis (daftar di ngrok.com, ambil authtoken di dashboard):

```powershell
winget install ngrok.ngrok
ngrok config add-authtoken <TOKEN>
```

   Akun gratis ngrok mendapat satu domain tetap (lihat menu Domains di dashboard). Tulis domain itu
   di `.env` sebagai `NGROK_DOMAIN`, supaya alamat yang dibagikan ke kelompok lain tidak berubah.

## Menjalankan

```powershell
.\jalankan.ps1
```

Skrip ini membuat `.venv` kalau belum ada, menyalakan API di port 5000, menunggu sampai
`/api/v1/health` menjawab, lalu membuka tunnel ngrok. Selama skrip berjalan, laptop tidak akan
sleep. Tekan Ctrl+C untuk mematikan API dan ngrok sekaligus.

Alamat publik muncul di baris `Forwarding` ngrok, bentuknya `https://<domain>.ngrok-free.dev`.
Bagikan alamat ini ke kelompok lain. Dokumentasinya ada di `/docs`.

Kalau hanya ingin mencoba di laptop sendiri tanpa ngrok:

```powershell
.\jalankan.ps1 -Lokal
```

Lalu buka `http://127.0.0.1:5000/docs`.

Kalau PowerShell menolak menjalankan skrip, izinkan sekali untuk akun sendiri:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Hal yang perlu diingat:

- Kelompok lain hanya bisa memanggil API selama laptop menyala dan `jalankan.ps1` berjalan.
  Sebelum demo, nyalakan dulu dan buka `/api/v1/health` lewat alamat ngrok.
- Event keluar yang belum terkirim tetap tersimpan di `catatan_event` dan dikirim begitu API
  menyala lagi. Event dari kelompok lain yang datang saat API mati dikirim ulang oleh pengirimnya.
- Port 5432 Supabase sering diblokir jaringan kampus. Pakai port 6543.
- Supabase gratis mem-pause project yang seminggu tidak dipakai. Buka project-nya beberapa hari
  sebelum demo.

## Dashboard web

Dashboard dibuka di alamat yang sama dengan API: `http://127.0.0.1:5000/` di laptop, atau alamat
ngrok untuk orang lain. `/api/v1/...` tetap untuk kelompok lain, halaman lain untuk staf HR dan karyawan.
Tampilannya dirancang untuk desktop. Font memakai font bawaan sistem (Segoe UI di Windows, SF Pro di
Mac), sama seperti Notion, jadi tidak ada file font yang perlu diunduh.

Akun pertama:

```powershell
.venv\Scripts\python -m hrm_api.cli buat-akun EMP-0002 sari --peran KARYAWAN,MANAJER_HR
.venv\Scripts\python -m hrm_api.cli akun-demo    # 5 akun demo, password dari DEMO_PASSWORD
```

Selebihnya akun dibuat dari halaman Akun & peran.

### Menambah halaman modul

1. Di `hrm_api/web/menu.py`, cari entri menu modulnya dan kosongkan `rencana` (atau tambah entri baru).
2. Buat `hrm_api/web/<modul>.py`:

   ```python
   from fastapi import APIRouter, Depends, Request
   from .akses import butuh_menu
   from .tampilan import render

   router = APIRouter(include_in_schema=False)

   @router.get("/cuti-saya")
   def cuti_saya(request: Request, p=Depends(butuh_menu("cuti_saya"))):
       return render(request, "cuti/saya.html", aktif="cuti_saya")
   ```

3. Daftarkan modulnya di `pasang_web()` (`hrm_api/web/__init__.py`), sebelum `placeholder`.
4. Buat template di `hrm_api/templates/<modul>/` yang diawali `{% extends "dasar.html" %}` lalu
   `{% import "_komponen.html" as k %}`, dan pakai makro `k.pil`, `k.av`, `k.strip`, `k.kosong`, `k.kartu_h`.
5. Form POST wajib membawa `<input type="hidden" name="csrf" value="{{ csrf }}">` dan route-nya
   memanggil `cek_csrf(request, csrf)`. Setelah berhasil, kembalikan `alihkan(url, "pesan toast")`.

## Isi folder

| File | Fungsi |
|---|---|
| `jalankan.ps1` | Menyalakan API dan tunnel ngrok dengan satu perintah |
| `hrm_api/skema.py` | Bentuk request dan response (Pydantic). Dari sini `/docs` dan `openapi.json` dibuat |
| `hrm_api/auth.py` | `POST /api/v1/auth/token` (client credentials ke JWT), cek scope, tanda tangan HMAC |
| `hrm_api/routes_karyawan.py` | `/employees/{id}`, `/employees/{id}/payee`, `/employees/available`, `/employees/{id}/approvers`, `/departments`, `/attendance` |
| `hrm_api/routes_payroll.py` | `GET /payroll-runs/{id}/summary`, `POST /payroll-runs/{id}/approval` (wajib Idempotency-Key) |
| `hrm_api/routes_event.py` | `POST /api/v1/events`, webhook masuk dari kelompok lain (cek HMAC, anti dobel) |
| `hrm_api/outbox.py` | Mengirim event HRM, diulang setelah 1, 5, lalu 15 menit. Dijalankan otomatis di dalam API |
| `hrm_api/klien_modul.py` | Memanggil API Finance dan CRM (komisi, pinjaman, cek anggaran, KPI) |
| `hrm_api/cli.py` | `kirim-event`, `tarik-finance PAY-2026-12`, `ekspor-openapi openapi.json` |
| `openapi.json` | Kontrak API HRM untuk repo OpenAPI bersama |
| `tests/test_integrasi.py` | 17 tes alur integrasi |

Kalau ada endpoint yang diubah, perbarui `openapi.json` dengan:

```powershell
.venv\Scripts\python -m hrm_api.cli ekspor-openapi openapi.json
```

## Tes

```powershell
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python scripts\uji_lokal.py
```

Tes memakai PostgreSQL sementara yang diisi `supabase/01-06`, jadi Supabase asli tidak tersentuh.
Hasil saat ini: 54 tes lolos (17 integrasi, 15 unit web, 22 dashboard).

## Yang belum dibuat

Perhitungan gaji (BPJS, PPh 21 TER, lembur), halaman untuk HR dan karyawan, serta login
karyawan belum dibuat. Kerangka ini hanya mencakup bagian integrasi dengan modul lain.
