# HRM TelkoNusa

Modul HRM untuk Blueprint Integrasi TelkoNusa (UAS IAK). API-nya FastAPI dan databasenya
Supabase (PostgreSQL, schema `hrm`). Finance, CRM, dan SCM mengambil data karyawan dari HRM;
HRM mengirim payroll ke Finance dan mengambil KPI dari CRM. Semua lewat REST API dengan API key per kelompok.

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
| Admin sistem | Koneksi modul (`/koneksi`): alamat ngrok HRM, API key per kelompok, isian alamat dan API key Finance, CRM, SCM, status dua arah. Staf HR, Staf Payroll, dan Manajer HR bisa melihat statusnya |

Mesin hitung payroll ada di `api/modules/payroll/hitung.py` dan mengikuti tabel "Komponen payroll" di
blueprint (contoh Rina: bruto 6.760.115, bersih 6.432.209). Slip terbit saat Staf Payroll menandai payroll lunas.

## Menyambungkan ke kelompok lain (ngrok)

### API HRM untuk Finance, CRM, SCM

Semua dipanggil dengan `Authorization: Bearer <API key HRM untuk kelompok itu>` dan
`ngrok-skip-browser-warning: 1`. Gaji dan rekening tidak pernah ada di data karyawan.

| Endpoint HRM | Isi | Boleh |
|---|---|---|
| `GET /api/v1/health` | Cek server. Dengan API key, jawabannya menyebut kelompok kalian dan HRM mencatat kalian tersambung | Semua |
| `GET /api/v1/employees` | Daftar karyawan: ID, nama, jabatan, kelompok kerja, departemen, pusat biaya, area, kota, email, status, atasan. Saring dengan `department` (DEP-06 atau CC-600), `work_group` (KANTOR, TEKNISI, SUPPORT, GUDANG), `area`, `city`, `status` (default ACTIVE, atau ALL), `q` (nama), `available_on` (YYYY-MM-DD, buang yang cuti) | Semua |
| `GET /api/v1/employees/{employee_id}` | Satu karyawan | Semua |
| `GET /api/v1/departments` | Departemen, pusat biaya, jumlah karyawan aktif | Semua |
| `GET /api/v1/payroll/{payroll_id}` | Rincian gaji per karyawan (bank, rekening, gaji bersih) | Finance |

### API kelompok lain yang dipanggil HRM

| Kelompok | Endpoint mereka | Untuk |
|---|---|---|
| Finance | `POST /api/v1/payroll-requests`, `GET /api/v1/payroll-requests/{payroll_id}` | Kirim rincian gaji, ambil invoice |
| CRM | `GET /api/v1/kpi?employee_id=EMP-0042&period=2026-Q4` → `{"score": 87.5, "kpi_id": "..."}` | Nilai KPI |
| Semua | `GET /api/v1/health` | Status "HRM → mereka" di halaman Koneksi (untuk SCM opsional) |

### Langkah menyambung

1. Jalankan `start.bat`. ngrok ikut menyala. Pertama kali, skrip meminta domain tetap ngrok (gratis, dari
   dashboard.ngrok.com > Domains) supaya alamat HRM tidak berganti setiap start.
2. Masuk sebagai Admin sistem (`sari`), buka **Koneksi modul**. Di kartu tiap kelompok tekan **Buat API key**, lalu
   **Salin paket koneksi** (`HRM_API_URL` dan `HRM_API_KEY`) dan kirim ke kelompok itu lewat chat pribadi.
3. Isi alamat ngrok dan API key aplikasi mereka di kartu yang sama, tekan **Simpan dan tes**. HRM langsung
   memanggil `/api/v1/health` mereka dan menampilkan hasilnya.
4. Status tiap kelompok: **{kelompok} → HRM** (kapan terakhir mereka memanggil API HRM dan endpoint-nya) dan
   **HRM → {kelompok}** (server mereka menjawab atau tidak). **Tersambung** kalau kedua arah jalan (SCM cukup satu arah).

Semua tersimpan di database. Setelah tersambung, tidak perlu diisi ulang walaupun `start.bat` dimatikan dan dinyalakan
lagi, asal alamat ngrok kedua pihak tetap. Halaman Koneksi bisa dilihat Staf HR, Staf Payroll, dan Manajer HR (status
saja); membuat key dan mengubah isian hanya Admin sistem.

### Log koneksi

Di bawah kartu-kartu itu ada **Log koneksi**: setiap panggilan kelompok lain ke API HRM (yang membawa API key) dan
setiap panggilan HRM ke mereka, dengan waktu sampai detik, endpoint, kode HTTP, dan lamanya. Bisa disaring per kelompok
dan per arah, dan diperbarui sendiri tiap 5 detik. Log lebih dari 14 hari dibuang otomatis.

### Membuka beberapa role sekaligus untuk demo

Sesi masuk disimpan per alamat, dan Chrome/Edge mengarahkan semua `*.localhost` ke komputer sendiri. Jadi buka satu tab
per akun, semuanya aktif bersamaan:

| Tab | Akun | Untuk |
|---|---|---|
| `http://sari.localhost:5000` | `sari` (Manajer HR + Admin sistem) | Menyetujui payroll, memantau Koneksi modul dan log |
| `http://lina.localhost:5000` | `lina` (Staf HR) | Penilaian kinerja, ambil KPI dari CRM |
| `http://dimas.localhost:5000` | `dimas` (Staf Payroll) | Hitung payroll, kirim ke Finance, ambil invoice, tandai lunas |
| `http://rina.localhost:5000` | `rina` (Karyawan) | Melihat slip gaji dan nilai kinerja yang terbit |

Bisa ditambah `http://teguh.localhost:5000` untuk Atasan. Nama subdomainnya bebas, hanya penanda tab. Jangan masuk dua
akun di alamat yang sama, karena login kedua mengganti sesi yang pertama.

### Alur payroll dengan Finance

| Langkah | Role (akun demo) | Halaman |
|---|---|---|
| 1. Hitung payroll | Staf Payroll (`dimas`) | Periode payroll > Hitung semua karyawan |
| 2. Setujui | Manajer HR (`sari`) | Menunggu saya |
| 3. Kirim rincian ke Finance | Staf Payroll | Periode payroll > Pembayaran lewat Finance |
| 4. Ambil invoice dari Finance | Staf Payroll | Periode payroll |
| 5. Tandai lunas | Staf Payroll | Periode payroll; slip terbit, karyawan (`rina`) melihatnya di Slip gaji |

Rincian yang dikirim per karyawan: nama, jabatan, departemen, pusat biaya, bank, nomor rekening, gaji kotor,
potongan, gaji bersih, beban perusahaan, plus total. Jawaban invoice yang diharapkan:
`{"invoice_no": "INV-...", "invoice_date": "2026-11-27", "amount": 6432209, "status": "ISSUED"}`. Kalau Finance
langsung membalas invoice saat rincian dikirim, langkah 4 terlewati. Kalau API Finance mati, rincian bisa diunduh
sebagai JSON dan nomor invoice diketik manual.

### Alur KPI dengan CRM

Staf HR (`lina`) membuka **Kinerja & sertifikat**, pilih karyawan dan kuartal, sumber KPI **Ambil dari CRM**, kosongkan
nilai KPI, isi nilai perilaku, simpan. HRM memanggil `GET /api/v1/kpi` CRM dan menyimpan nilai beserta `kpi_id`-nya.
