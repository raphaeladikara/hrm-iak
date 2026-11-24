# API HRM TelkoNusa (FastAPI + Supabase + Render)

Kerangka API yang menghubungkan HRM dengan CRM, SCM, dan Finance sesuai Blueprint Integrasi.
Penjelasan untuk kelompok lain ada di `../Dokumen/Rancangan Integrasi HRM.pdf` (ringkas) dan
`../Dokumen/Panduan Integrasi HRM.pdf` (rinci).

API dijalankan di Render (gratis), database di Supabase (gratis). Jadi tidak ada laptop yang harus
menyala terus. Worker pengirim event ikut berjalan di dalam proses API, jadi cukup satu layanan.

## Deploy ke Render

1. Jalankan `../supabase/01` sampai `05` di SQL Editor Supabase (`06` hanya untuk demo).
2. Buat role `hrm_app` dengan blok di bagian bawah `04_keamanan.sql` (ganti password dulu).
3. Push repo ini ke GitHub (file `.env` tidak ikut karena ada di `.gitignore`).
4. Di Render: New > Web Service > pilih repo, lalu isi:
   - Root Directory: `api`
   - Runtime: Python 3, versi dibaca dari `.python-version` (3.11)
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
   - Instance Type: Free
   - Health Check Path: `/api/v1/health`
5. Di menu Environment, isi semua variabel dari `.env.example`. `DATABASE_URL` wajib memakai
   Transaction pooler Supabase (port 6543), karena koneksi langsung Supabase hanya lewat IPv6.
6. Setelah deploy selesai, alamatnya berbentuk `https://<nama-layanan>.onrender.com`.
   Bagikan alamat ini ke kelompok lain, dokumentasinya ada di `/docs`.

Batasan paket gratis yang perlu diingat:

- Layanan tidur setelah 15 menit tanpa request, dan request pertama sesudahnya butuh sekitar 1 menit.
  Sebelum demo, buka `/api/v1/health` dulu supaya layanan sudah bangun. Kelompok lain yang mendapat
  timeout cukup mengulang request, sesuai aturan retry di blueprint.
- Selama tidur, event keluar tetap tersimpan di `catatan_event` dan dikirim begitu layanan bangun.
- Supabase gratis mem-pause project yang seminggu tidak dipakai. Buka project-nya beberapa hari
  sebelum demo.

## Menjalankan di laptop (untuk mengembangkan)

```powershell
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env    # lalu isi nilainya
.venv\Scripts\uvicorn app:app --port 5000
```

Buka `http://localhost:5000/docs` untuk mencoba endpoint.

## Isi folder

| File | Fungsi |
|---|---|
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

Tes butuh database baru yang sudah diisi file `01` sampai `06`. Jangan pakai database Supabase
yang sedang dipakai, karena tes ini mengubah data.

```powershell
$env:TEST_DATABASE_URL = "postgresql://postgres:password@localhost:5432/hrm_test"
.venv\Scripts\python -m pytest -v
```

## Yang belum dibuat

Perhitungan gaji (BPJS, PPh 21 TER, lembur), halaman untuk HR dan karyawan, serta login
karyawan belum dibuat. Kerangka ini hanya mencakup bagian integrasi dengan modul lain.
