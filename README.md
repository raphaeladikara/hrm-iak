# HRM TelkoNusa

Modul HRM untuk Blueprint Integrasi TelkoNusa (UAS IAK). API-nya FastAPI dan databasenya
Supabase (PostgreSQL, schema `hrm`). Modul ini terhubung ke Finance (payroll) dan CRM (KPI)
lewat REST API.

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

`start-lokal.bat` tidak menyalakan ngrok, jadi Finance dan CRM tidak bisa memanggil API HRM. Tombol
kirim rincian ke Finance tetap bisa dipakai karena HRM yang memanggil mereka.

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
| Staf Payroll | Periode payroll (buat, hitung, kirim rincian ke Finance, ambil invoice, tandai lunas), Komponen gaji, Slip semua karyawan |
| Manajer HR | Menunggu saya (persetujuan payroll tahap HR, cuti tahap 2) |
| Staf HR, Manajer HR, Admin | Akun & peran |
| Admin sistem | Koneksi modul (`/koneksi`): alamat ngrok HRM, API key HRM, isian alamat dan API key Finance dan CRM |

Mesin hitung payroll ada di `api/modules/payroll/hitung.py` dan mengikuti tabel "Komponen payroll" di
blueprint (contoh Rina: bruto 6.760.115, bersih 6.432.209). Slip terbit saat Staf Payroll menandai payroll lunas.

## Menyambungkan ke kelompok lain (ngrok)

HRM hanya tersambung ke dua kelompok:

| Kelompok | Untuk | Yang HRM panggil di API mereka |
|---|---|---|
| Finance | Payroll | `POST /api/v1/payroll-requests` (rincian pembayaran gaji), `GET /api/v1/payroll-requests/{payroll_id}` (invoice) |
| CRM | KPI | `GET /api/v1/kpi?employee_id=EMP-0042&period=2026-Q4` → `{"score": 87.5, "kpi_id": "..."}` |

Semua panggilan membawa `Authorization: Bearer <API key>`.

1. Jalankan `start.bat`. ngrok ikut menyala.
2. Masuk dengan akun Admin sistem, buka **Koneksi modul** (`/koneksi`). Di sana ada alamat ngrok HRM yang
   sedang aktif dan tombol **Buat API key**. Bagikan keduanya ke Finance.
3. Di halaman yang sama, isi alamat ngrok Finance dan CRM serta API key dari mereka, lalu **Simpan**.
   Pengaturan disimpan di database, jadi `.env` tidak perlu diubah dan tidak perlu restart. Status
   **Tersambung** muncul kalau `GET /api/v1/health` mereka menjawab.

### Alur payroll dengan Finance

1. Staf Payroll menghitung, Manajer HR menyetujui (status Disetujui HR).
2. Staf Payroll menekan **Kirim rincian ke Finance**. Isinya per karyawan: nama, jabatan, departemen,
   pusat biaya, bank, nomor rekening, gaji kotor, potongan, gaji bersih, dan beban perusahaan, plus totalnya.
   Finance juga bisa menarik isi yang sama dari `GET /api/v1/payroll/{payroll_id}` milik HRM.
3. Setelah Finance menerbitkan invoice, tekan **Ambil invoice dari Finance**. Jawaban yang diharapkan:
   `{"invoice_no": "INV-...", "invoice_date": "2026-11-27", "amount": 6432209, "status": "ISSUED"}`.
   Kalau Finance langsung membalas invoice saat rincian dikirim, langkah ini terlewati otomatis.
4. Tekan **Tandai lunas**. Semua karyawan tercatat sudah ditransfer, slip gaji terbit, status jadi Lunas.

Kalau API Finance mati, rincian bisa diunduh sebagai file JSON dan nomor invoice diketik manual.

### KPI dari CRM

Di **Kinerja & sertifikat**, pilih sumber KPI **Ambil dari CRM** dan kosongkan nilai KPI. HRM mengambil
nilai dari CRM untuk karyawan dan kuartal itu.
