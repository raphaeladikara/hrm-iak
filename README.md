# HRM TelkoNusa

Modul HRM untuk Blueprint Integrasi TelkoNusa (UAS IAK). API-nya FastAPI dan databasenya
Supabase (PostgreSQL, schema `hrm`). Modul ini terhubung dengan CRM, SCM, dan Finance lewat
REST API dan webhook.

| Folder | Isi |
|---|---|
| `supabase/` | Skema database: 37 tabel di schema `hrm`, trigger, view, keamanan, data master. Jalankan `01` sampai `05` berurutan di SQL Editor (`06` hanya untuk demo). Lihat `supabase/README.md` |
| `api/` | API HRM dan dashboard web (FastAPI + Jinja2 + psycopg). Dijalankan di laptop dan dibuka ke internet lewat ngrok. Lihat `api/README.md` |

Repo ini hanya berisi kode aplikasi. Bahan tugas dan belajar (proposal, blueprint, ERD, PPT TM,
panduan integrasi, penjelasan fitur dashboard, mockup, dan rencana pengembangan) disimpan di folder
`Dokumen/` yang sengaja tidak masuk repo. Minta file-nya ke anggota kelompok kalau belum punya.

## Mulai cepat

Yang perlu ada di laptop: Windows 10/11 dan internet. Python dan ngrok tidak perlu dipasang dulu.

1. Clone repo ini (atau unduh ZIP dari GitHub lalu ekstrak), lalu klik dua kali `start-lokal.bat`.
2. Pada percobaan pertama, jendela hitam meminta `DATABASE_URL` dan `DEMO_PASSWORD` (minta ke Raphael lewat
   chat pribadi). Tempel, tekan Enter. `api/.env` dibuat otomatis dan `JWT_SECRET` diacak sendiri.
3. Kalau Python 3.11-3.13 belum ada, skrip memasang Python 3.12 untuk akun Windows itu (lewat winget, atau
   unduhan python.org kalau winget tidak ada). Lalu skrip membuat `.venv`, memasang paket (1-2 menit pertama
   kali, berikutnya langsung), membuat akun demo kalau belum ada, dan membuka
   `http://127.0.0.1:5000/`. Masuk dengan akun demo `rina`, `teguh`, `lina`, `dimas`, atau `sari`
   (`sari` adalah Manajer HR sekaligus Admin sistem, jadi bisa membuka halaman Koneksi modul).

Kalau `requirements.txt` berubah setelah `git pull`, paketnya otomatis dipasang ulang saat start berikutnya.
Semua anggota memakai database Supabase yang sama, jadi data yang diubah satu orang terlihat oleh yang lain.

Setelah itu cukup klik dua kali:

| File | Untuk |
|---|---|
| `start-lokal.bat` | Mencoba dashboard di laptop sendiri. Browser terbuka otomatis di `http://127.0.0.1:5000/` |
| `start.bat` | Sama, ditambah tunnel ngrok supaya orang lain bisa membuka lewat alamat `https://<domain>.ngrok-free.dev` |

`start.bat` mengunduh ngrok ke folder `.tools` kalau belum ada, lalu meminta authtoken ngrok (gratis, dari
dashboard.ngrok.com) sekali saja. Kalau authtoken dikosongkan atau ngrok gagal, dashboard tetap menyala
dalam mode lokal.

Dashboard dan API ada di alamat yang sama: `/` untuk staf HR dan karyawan, `/api/v1/...` dan `/docs`
untuk kelompok lain. Tutup jendela hitamnya untuk mematikan.

`start-lokal.bat` tidak mengirim event ke CRM, SCM, dan Finance. Pengiriman event hanya berjalan dari
laptop yang menyalakan `start.bat`, supaya event tidak dikirim dari banyak laptop sekaligus.

Sebelum API dinyalakan, skrip mengecek database dulu (maksimal 10 detik) dan menulis penyebabnya kalau gagal.
Pesan "tenant/user not found" berarti project Supabase sedang di-pause (free plan pause setelah 7 hari tidak
dipakai): buka dashboard Supabase, pilih project, lalu klik Restore.

Supaya tidak sampai di-pause, workflow GitHub Actions `Ping Supabase` (`.github/workflows/ping-supabase.yml`)
menjalankan satu query ringan setiap 2 hari. Workflow itu butuh secret repo `DATABASE_URL` yang dipasang sekali
oleh pemilik repo dari folder repo:

```powershell
(Select-String -Path api\.env -Pattern '^DATABASE_URL=(.*)').Matches[0].Groups[1].Value | gh secret set DATABASE_URL
```

Cek hasilnya di tab Actions, atau jalankan manual lewat Run workflow.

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
| Staf HR | Karyawan (tambah langsung, profil, ubah data, kontrak, offboarding), Absensi & shift (atur jadwal, koreksi), Pengajuan cuti & lembur (saldo), Kinerja & sertifikat (penilaian, sertifikat, disiplin), Rekrutmen (pelamar, seleksi, terima, onboarding), Data master (departemen, jabatan, tunjangan, area kerja) |
| Staf Payroll | Periode payroll (buat, tarik Finance, hitung), Komponen gaji, Slip semua karyawan |
| Manajer HR | Menunggu saya (persetujuan payroll tahap HR, cuti tahap 2) |
| Staf HR, Manajer HR, Admin | Integrasi modul (log event, kirim ulang), Akun & peran |
| Admin sistem | Koneksi modul (`/koneksi`): status sambungan ke CRM, SCM, dan Finance dua arah, isian `.env` yang kurang, alamat ngrok HRM, dan tombol kirim event uji |

Mesin hitung payroll ada di `api/modules/payroll/hitung.py` dan mengikuti tabel "Komponen payroll" di
blueprint (contoh Rina: bruto 6.760.115, bersih 6.432.209). Slip terbit otomatis saat Finance mengirim `payroll.paid`.

## Menyambungkan ke kelompok lain (ngrok)

1. Jalankan `start.bat`. Setelah siap, jendela hitam menulis alamat publik HRM: alamat API, endpoint token,
   dan webhook event. Bagikan ke kelompok CRM, SCM, dan Finance.
2. Isi `api/.env` per kelompok: `CLIENT_SECRET_<MODUL>` (kita berikan ke mereka), `WEBHOOK_SECRET_<MODUL>`
   (disepakati bersama), `WEBHOOK_URL_<MODUL>` dan `BASE_URL_<MODUL>` (alamat ngrok mereka), serta
   `HRM_CLIENT_SECRET_DI_<MODUL>` (secret HRM di API mereka). Nyalakan ulang `start.bat` setelah mengubah `.env`.
3. Buka `/koneksi` dengan akun Admin sistem. Tiap modul menunjukkan apakah server mereka menjawab, apakah token
   HRM diterima, apakah webhook siap, dan apakah mereka sudah memanggil API HRM. Tombol **Kirim event uji**
   mengirim event `hrm.ping` bertanda tangan untuk memastikan `WEBHOOK_SECRET` sudah sama di kedua sisi.

Event yang tujuannya belum diatur tidak dianggap terkirim. Event itu menunggu dan langsung dikirim begitu
alamat dan secret-nya diisi.

### Kelompok di monorepo TelcoNusa

Kelompok yang memakai monorepo [mirzamhy/telconusa](https://github.com/mirzamhy/telconusa) tidak perlu
mengubah kode. Di `.env` mereka, isi `HRM_API_URL` dengan alamat ngrok HRM (tanpa `/api/v1`). HRM ini
menjawab kontrak `contracts/openapi/hrm.yaml` mereka:

| Endpoint | Untuk |
|---|---|
| `POST /api/v1/auth/login`, `GET /api/v1/auth/me` | Login karyawan untuk crm-web, scm-web, finance-web. Kolom `email` diisi email kantor |
| `GET /api/v1/employees/available?role=TECHNICIAN&city_code=JKT` | Manajer CRM memilih teknisi (`is_busy`, `open_tickets`, `kpi_score`) |
| `GET /api/v1/employees/{code}` | Data karyawan dengan role, `department_code`, `cost_center_code`, status |
| `GET /api/v1/referrals/{code}`, `POST /api/v1/referrals` | Cek dan buat kode referral staf sales |
| `POST /internal/events` | `ticket.assigned`, `ticket.resolved`, `referral.used`, `technician.rated`, `payroll.paid`, `commission.finalized` |

Di `api/.env` HRM, isi `TELCONUSA_JWT_SECRET` dan `TELCONUSA_HMAC_SECRET` dengan `JWT_SECRET` dan
`HMAC_WEBHOOK_SECRET` monorepo, lalu arahkan `WEBHOOK_URL_<MODUL>` ke `<alamat mereka>/internal/events`.
Event keluar ke alamat itu ditandatangani dengan header `X-TelcoNusa-Signature`, dan HRM memanggil API mereka
dengan token layanan yang dibuat sendiri. Endpoint yang sama tetap melayani kelompok blueprint; bentuk
jawabannya dipilih dari jenis token pemanggil.

Akun login untuk aplikasi mereka (direktur, finance, SCM, gudang, CS) dibuat sekali dengan
`api\.venv\Scripts\python api\cli.py akun-mitra` (password sama dengan `DEMO_PASSWORD`).

Event keluar HRM: `employee.hired`, `employee.updated`, `employee.offboarding`, `employee.terminated`
(ke semua modul), `leave.approved` (ke CRM), `payroll.approved` (ke Finance).
