# HRM TelkoNusa

Modul HRM untuk Blueprint Integrasi TelkoNusa (UAS IAK). API-nya FastAPI dan databasenya
Supabase (PostgreSQL, schema `hrm`). Modul ini terhubung dengan CRM, SCM, dan Finance lewat
REST API dan webhook.

| Folder | Isi |
|---|---|
| `supabase/` | Skema database: 37 tabel di schema `hrm`, trigger, view, keamanan, data master. Jalankan `01` sampai `05` berurutan di SQL Editor (`06` hanya untuk demo). Lihat `supabase/README.md` |
| `api/` | API HRM dan dashboard web (FastAPI + Jinja2 + psycopg). Dijalankan di laptop dan dibuka ke internet lewat ngrok. Lihat `api/README.md` |
| `mockup/` | Mockup tampilan dashboard (`fondasi.html` versi awal, `redesain.html` versi sekarang) |
| `docs/` | Spec, rencana implementasi, dan `Penjelasan Fitur Dashboard HRMS TelkoNusa.pdf` (penjelasan setiap peran, halaman, dan fitur) |

Folder `Dokumen/` (proposal, blueprint, ERD, rancangan, dan panduan integrasi) sengaja tidak
dimasukkan ke repo. Minta file-nya ke anggota kelompok kalau belum punya.

## Mulai cepat

Yang perlu ada di laptop: Windows, Python 3.11, 3.12, atau 3.13 (centang "Add to PATH" atau pakai
launcher `py`), dan koneksi internet untuk memasang paket pertama kali.

1. Clone repo ini, lalu klik dua kali `start-lokal.bat`.
2. Pada percobaan pertama, `api/.env` dibuat otomatis dari `api/.env.example` dan terbuka di Notepad.
   Isi `DATABASE_URL`, `JWT_SECRET`, dan `DEMO_PASSWORD` (isinya minta ke Raphael lewat chat pribadi),
   simpan, lalu klik dua kali `start-lokal.bat` lagi.
3. Skrip membuat `.venv`, memasang paket (1-2 menit pertama kali, berikutnya langsung), lalu membuka
   `http://127.0.0.1:5000/`. Masuk dengan akun demo `rina`, `teguh`, `lina`, `dimas`, atau `sari`.

Kalau `requirements.txt` berubah setelah `git pull`, paketnya otomatis dipasang ulang saat start berikutnya.
Semua anggota memakai database Supabase yang sama, jadi data yang diubah satu orang terlihat oleh yang lain.

Setelah itu cukup klik dua kali:

| File | Untuk |
|---|---|
| `start-lokal.bat` | Mencoba dashboard di laptop sendiri. Browser terbuka otomatis di `http://127.0.0.1:5000/` |
| `start.bat` | Sama, ditambah tunnel ngrok supaya orang lain bisa membuka lewat alamat `https://<domain>.ngrok-free.dev` |

Dashboard dan API ada di alamat yang sama: `/` untuk staf HR dan karyawan, `/api/v1/...` dan `/docs`
untuk kelompok lain. Tutup jendela hitamnya untuk mematikan.

`start-lokal.bat` tidak mengirim event ke CRM, SCM, dan Finance. Pengiriman event hanya berjalan dari
laptop yang menyalakan `start.bat`, supaya event tidak dikirim dari banyak laptop sekaligus.

Kalau gagal: pesan "address already in use" atau "API berhenti saat start" biasanya berarti port 5000 dipakai aplikasi lain (tutup dulu, atau jalankan
`api\jalankan.ps1 -Lokal -Buka -Port 5050`). "Database tidak bisa dihubungi" biasanya karena jaringan kampus
memblokir Supabase; coba hotspot HP, dan pastikan `DATABASE_URL` memakai port 6543.

## Aturan

- Skema database hanya diubah lewat file SQL di `supabase/`. Tidak memakai Alembic atau
  `create_all`, supaya trigger, constraint, dan RLS tetap sama dengan rancangan.
- Semua tabel ada di schema `hrm`, bukan `public`. Di Table Editor Supabase, pilih schema `hrm`.
- File `.env` tidak boleh di-commit.

## Modul dashboard

| Peran | Halaman |
|---|---|
| Karyawan | Absensi saya (absen masuk/pulang, koreksi), Jadwal shift, Cuti & lembur (ajukan, batalkan), Slip gaji (cetak/PDF) |
| Atasan | Persetujuan tahap 1 cuti dan lembur, Kehadiran tim (matriks bulanan) |
| Staf HR | Karyawan (profil, ubah data, kontrak, offboarding), Absensi & shift (atur jadwal, koreksi), Pengajuan cuti & lembur (saldo), Kinerja & sertifikat (penilaian, sertifikat, disiplin), Rekrutmen (pelamar, seleksi, terima, onboarding) |
| Staf Payroll | Periode payroll (buat, tarik Finance, hitung), Komponen gaji, Slip semua karyawan |
| Manajer HR | Menunggu saya (persetujuan payroll tahap HR, cuti tahap 2) |
| Staf HR, Manajer HR, Admin | Integrasi modul (log event, kirim ulang), Akun & peran |

Mesin hitung payroll ada di `api/hrm_api/payroll_hitung.py` dan mengikuti tabel "Komponen payroll" di
blueprint (contoh Rina: bruto 6.760.115, bersih 6.432.209). Slip terbit otomatis saat Finance mengirim `payroll.paid`.
