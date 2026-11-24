# Fondasi Dashboard HRMS TelkoNusa

Tanggal: 24 November 2026
Status: rancangan, menunggu review
Mockup yang sudah di-ACC: [`mockup/fondasi.html`](../../../mockup/fondasi.html)

## 1. Tujuan

Membuat dasar aplikasi web HRMS yang dipakai staf HR dan karyawan, supaya tiga anggota lain
bisa membangun modul mereka (Data Karyawan, Absensi/Cuti/Lembur, Payroll/Kinerja) secara
paralel di atas pola yang sama. Fondasi selesai kalau:

1. Pengguna bisa masuk dengan username dan password, lalu keluar lagi.
2. Setiap peran melihat menu dan beranda yang sesuai, dan tidak bisa membuka halaman di luar haknya
   walaupun URL-nya diketik langsung.
3. Tampilan sama dengan mockup yang sudah di-ACC, di desktop, HP, tema terang, dan tema gelap.
4. Menambah halaman modul baru cukup dengan satu file route, satu folder template, dan satu baris
   di daftar menu.
5. Staf HR bisa membuat akun dan memberi peran tanpa membuka Supabase.

## 2. Di luar cakupan Fondasi

Logika modul tidak dikerjakan di sini. Absen masuk/pulang, pengajuan dan persetujuan cuti/lembur,
perhitungan dan persetujuan payroll, data karyawan, kinerja, dan rekrutmen masing-masing punya spec
sendiri. Di Fondasi, halaman modul tampil sebagai halaman "dirancang di tahap berikutnya" seperti di
mockup, dan tombol aksi di beranda mengarah ke halaman modulnya.

Pilihan "Lihat sebagai" di sidebar mockup hanya untuk presentasi desain dan tidak ikut dibangun.

## 3. Pendekatan

| Pilihan | Kelebihan | Kekurangan |
|---|---|---|
| **A. Template Jinja2 disajikan FastAPI yang sama (dipilih)** | Satu proses, satu `jalankan.ps1`, satu alamat ngrok. Sesuai Proposal 2.6 ("HTML dan CSS ... disajikan oleh FastAPI"). Anggota cukup paham Python dan HTML. CSS mockup bisa dipakai hampir apa adanya | Interaksi yang kaya perlu JavaScript tangan, tanpa komponen React |
| B. Aplikasi Next.js terpisah (seperti System Organizer) | Komponen 21st.dev bisa dipasang langsung | Dua proses dan dua tunnel, CORS, anggota harus belajar React dan TypeScript, dan Proposal harus direvisi |
| C. Halaman statis + JavaScript yang memanggil API JSON | Pemisahan tampilan dan data jelas | Setiap halaman butuh endpoint JSON sendiri ditambah kode render di browser, jadi kerjanya dua kali |

Pilihan A dipakai. JavaScript hanya untuk perilaku di sisi browser: Ctrl K, sidebar yang bisa
diciutkan, laci di HP, tema, toast, dan keadaan loading tombol. Semua data dirender di server.

## 4. Arsitektur

```
api/
  app.py                      tetap: uvicorn app:app
  hrm_api/
    __init__.py               create_app(): pasang router API (/api/v1) dan router web (/)
    web/
      __init__.py             router web, Jinja2Templates, mount /static
      sesi.py                 hash password, cookie sesi, dependency pengguna_aktif / butuh_peran
      menu.py                 daftar menu tunggal: kunci, label, ikon, URL, peran, penghitung
      halaman_masuk.py        GET/POST /masuk, POST /keluar
      beranda.py              GET / (beranda sesuai peran utama)
      akun.py                 /akun: daftar, buat, ubah peran, nonaktifkan
      integrasi.py            /integrasi: log catatan_event, kirim ulang yang gagal
      placeholder.py          halaman "dirancang di tahap berikutnya" untuk menu modul
      kueri.py                kueri baca untuk beranda (ringkasan, antrean, jadwal)
    templates/
      dasar.html              kerangka: sidebar, bar atas, tab bar HP, wadah toast, dialog Ctrl K
      _komponen.html          makro Jinja: tombol, pil status, avatar, strip, kartu, baris, tabel, kosong
      masuk.html
      beranda/karyawan.html, atasan.html, staf_hr.html, staf_payroll.html, manajer_hr.html
      akun.html, integrasi.html, placeholder.html
      galat/403.html, 404.html, 500.html
    static/
      app.css                 token dan komponen dari mockup
      app.js                  Ctrl K, sidebar, laci, tema, toast, tombol loading
      wave.js                 gelombang WebGL halaman masuk
```

Router web dan router API berada di aplikasi FastAPI yang sama. Awalan `/api/v1` tetap milik
integrasi antar-modul dan tidak berubah.

### 4.1 Menu sebagai satu sumber

`menu.py` berisi satu daftar. Sidebar, tab bar HP, hasil Ctrl K, dan pengecekan akses semuanya
dibaca dari daftar ini, jadi tidak ada menu yang terlihat tapi terlarang, atau sebaliknya.

```python
Menu(kunci="persetujuan", label="Persetujuan", ikon="check", url="/persetujuan",
     peran={"ATASAN"}, grup="Tim saya", hitung=kueri.jumlah_antrean_atasan)
```

`butuh_menu("persetujuan")` adalah dependency route yang menolak dengan 403 kalau peran pengguna
tidak ada di `peran` menu itu. Modul baru menambah satu entri `Menu`, satu file route, dan satu
folder template.

### 4.2 Peran

Peran dibaca dari `hrm.pengguna_peran` (6 peran sudah ada di `05_data_master.sql`):

| Peran | Grup menu | Beranda |
|---|---|---|
| KARYAWAN | Saya: Beranda, Absensi saya, Jadwal shift, Cuti & lembur, Slip gaji | karyawan |
| ATASAN | Saya + Tim saya: Persetujuan, Kehadiran tim | atasan |
| STAF_HR | Kelola: Karyawan, Absensi & shift, Cuti & lembur, Kinerja & sertifikat, Rekrutmen. Sistem: Integrasi modul, Akun & peran | staf_hr |
| STAF_PAYROLL | Payroll: Periode payroll, Komponen gaji, Slip gaji | staf_payroll |
| MANAJER_HR | Persetujuan: Menunggu saya. Kelola: Karyawan, Payroll, Kinerja & disiplin. Sistem: Integrasi modul, Akun & peran | manajer_hr |
| ADMIN_SISTEM | Sistem: Integrasi modul, Akun & peran | langsung ke `/integrasi` |

Satu orang bisa punya beberapa peran. Menu yang tampil adalah gabungan menu dari semua perannya,
tanpa duplikat. Beranda memakai peran dengan prioritas tertinggi:
MANAJER_HR > STAF_PAYROLL > STAF_HR > ADMIN_SISTEM > ATASAN > KARYAWAN.

### 4.3 Sesi dan login

- Password disimpan di `hrm.pengguna.password_hash` dengan `hashlib.scrypt` bawaan Python
  (salt acak 16 byte, n=2^14, r=8, p=1), format `scrypt$n$r$p$salt$hash`. Tidak perlu paket tambahan.
- Setelah login berhasil, server mengirim cookie `hrm_sesi` berisi JWT HS256 dengan klaim `sub`
  (pengguna_id), `aud="web"`, dan `exp` 8 jam. Cookie diberi `HttpOnly`, `SameSite=Lax`, dan `Secure`
  kalau diakses lewat HTTPS (ngrok). Kuncinya `JWT_SECRET` yang sama, tetapi token API antar-modul
  memakai `aud` yang berbeda, jadi token yang satu tidak bisa dipakai untuk yang lain.
- Setiap request web memuat ulang pengguna dan perannya dari database, sehingga akun yang dinonaktifkan
  atau perannya dicabut langsung berlaku tanpa menunggu cookie kedaluwarsa.
- Form POST membawa token CSRF (nilai acak di cookie terpisah, dicocokkan dengan isian tersembunyi).
- Gagal login 5 kali untuk username yang sama dalam 10 menit akan ditahan 10 menit (dicatat di memori
  proses). Pesan gagal selalu sama, "Username atau password salah", supaya tidak membocorkan username
  mana yang ada.
- `login_terakhir` diperbarui setiap kali login berhasil.

### 4.4 Akun demo dan data

- Karyawan contoh belum ada yang berjabatan Staf HR. `06_data_contoh.sql` ditambah satu baris
  **EMP-0010 Lina Rahma, Staf HR, atasan EMP-0002**. Supabase yang sudah terisi cukup menjalankan
  baris itu saja, karena insert-nya memakai `on conflict do nothing`.
- Perintah baru `py -m hrm_api.cli buat-akun <karyawan_id> <username> --peran KARYAWAN,STAF_HR`
  meminta password lewat prompt, lalu menyimpan hash-nya. Perintah `akun-demo` membuat 5 akun demo
  mockup (rina, teguh, lina, dimas, sari) dengan password yang dibaca dari `.env` (`DEMO_PASSWORD`),
  jadi tidak ada password yang tertulis di repo.

## 5. Halaman

Semua halaman memakai kerangka `dasar.html` dan makro `_komponen.html`. Isi visual mengikuti mockup.

| Halaman | Isi di Fondasi | Sumber data |
|---|---|---|
| `/masuk` | Form, pesan galat di bawah field, panel gelombang WebGL. Tanpa daftar akun demo kecuali `DEMO=1` di `.env` | `hrm.pengguna` |
| `/` karyawan | Kartu absen hari ini (jam masuk, status, tombol ke halaman Absensi saya), sisa cuti tahunan, 3 pengajuan terakhir, slip terakhir, jadwal 4 hari, peringatan sertifikat yang habis dalam 60 hari | `absensi`, `jadwal_shift`, `saldo_cuti`, `cuti`, `lembur`, `slip_gaji`, `sertifikat` |
| `/` atasan | Strip ringkasan tim, antrean cuti/lembur bawahan langsung, kehadiran tim hari ini | `karyawan.atasan_id`, `cuti`, `lembur`, `absensi` |
| `/` staf HR | Strip ringkasan, daftar "Perlu ditindak" (onboarding belum lengkap, koreksi absen, kontrak dan sertifikat yang hampir habis), karyawan per departemen | `onboarding`, `koreksi_absensi`, `kontrak_kerja`, `sertifikat`, `v_departemen` |
| `/` staf payroll | Periode payroll aktif dengan stepper tahap, catatan pemisahan tugas, strip ringkasan, masukan periode (komisi, lembur, potongan) | `periode_payroll`, `payroll_karyawan`, `detail_payroll`, `catatan_event` |
| `/` manajer HR | Kartu payroll yang menunggu persetujuan, keputusan lain, status integrasi per modul | `v_ringkasan_payroll`, `cuti`, `kontrak_kerja`, `catatan_event` |
| `/akun` | Tabel akun, buat akun untuk karyawan yang belum punya, ubah peran, nonaktifkan, atur ulang password | `pengguna`, `pengguna_peran` |
| `/integrasi` | Strip status per modul, saringan Semua/Gagal/Masuk/Keluar, pencarian, tabel event, tombol "Kirim ulang yang gagal" | `catatan_event` |
| Menu modul lain | Halaman placeholder berisi daftar isi yang direncanakan | - |

Beranda hanya membaca data. Tombol aksi di beranda (Absen pulang, Setujui, Setujui payroll)
mengarah ke halaman modulnya. Begitu modul itu selesai dibangun, tombol tersebut memanggil
aksinya langsung tanpa mengubah tampilan beranda.

Kalau tabel sumber masih kosong, setiap kartu menampilkan keadaan kosong yang menjelaskan isinya
(contoh: "Belum ada pengajuan. Ajukan cuti atau lembur dari halaman Cuti & lembur."), bukan angka 0
tanpa keterangan.

## 6. Penanganan galat

- `pasang_penanganan` di `errors.py` saat ini menjawab semua galat dalam JSON. Penanganan dipisah:
  path `/api/...` tetap JSON sesuai format blueprint, path lain mendapat halaman HTML.
- Belum login: dialihkan ke `/masuk?lanjut=<path>`, lalu kembali ke halaman semula setelah masuk.
- Tidak berhak: halaman 403 "Halaman ini bukan untuk peran Anda" dengan tautan ke Beranda.
- Halaman tidak ada: 404 dengan kotak pencarian Ctrl K.
- Database tidak bisa dihubungi: halaman 500 "Database sedang tidak bisa dihubungi. Coba lagi
  sebentar lagi.", dan galatnya dicatat ke log.
- Form yang gagal validasi dirender ulang dengan isian yang sudah diketik dan pesan di bawah field.

## 7. Tampilan

- `static/app.css` diambil dari CSS mockup: token terang dan gelap, komponen, dan aturan HP. Nilai
  yang tadinya ditulis di atribut `style` pada mockup dipindah ke kelas.
- Font Manrope dan JetBrains Mono di-host sendiri di `static/font/`, supaya tetap tampil walaupun
  laptop demo tidak bisa mengakses Google Fonts.
- Tema tersimpan di `localStorage` dan dipasang sebelum halaman digambar, supaya tidak berkedip.
- Status sidebar (diciutkan atau tidak) dan grup menu yang dilipat juga tersimpan di `localStorage`.
- Aturan dari mockup tetap berlaku: tanpa garis warna di sisi kartu, tanpa label kecil di atas judul,
  tanpa gradient teks, mono hanya untuk data, status selalu berupa tanda dan kata, dan gerak
  dimatikan saat `prefers-reduced-motion`.

## 8. Pengujian

Tes baru di `api/tests/test_web.py`, berjalan di database uji yang sama dengan 17 tes integrasi
(`TEST_DATABASE_URL`, diisi `supabase/01–06` ditambah akun demo):

1. Login benar mengarah ke `/`, login salah menampilkan pesan yang sama untuk username dan password.
2. Percobaan ke-6 dalam 10 menit ditahan.
3. Tanpa cookie, `/` dialihkan ke `/masuk?lanjut=/`.
4. Untuk setiap peran demo: menu yang tampil sesuai tabel 4.2, dan setiap URL di luar menunya
   menjawab 403.
5. Pengguna dengan dua peran (Teguh: KARYAWAN + ATASAN) melihat gabungan menu dan beranda atasan.
6. Akun yang dinonaktifkan langsung tertolak pada request berikutnya.
7. POST tanpa token CSRF ditolak.
8. Token API antar-modul tidak bisa dipakai sebagai cookie sesi, dan sebaliknya.
9. Beranda setiap peran tampil tanpa galat, baik dengan data contoh maupun dengan tabel kosong.
10. `/api/v1/...` tetap menjawab JSON untuk galat, halaman web menjawab HTML.
11. Staf HR bisa membuat akun untuk karyawan yang belum punya akun, lalu akun itu bisa langsung login.

Pemeriksaan tampilan dilakukan di browser pada lebar 1280, 768, dan 375 px, tema terang dan gelap,
lalu dibandingkan dengan mockup.

## 9. Ketergantungan baru

`jinja2` dan `python-multipart` (untuk form), ditambahkan ke `requirements.txt`. Selebihnya memakai
paket yang sudah ada.

## 10. Urutan kerja

1. Penanganan galat dipisah (API JSON, web HTML), `sesi.py`, perintah `buat-akun` dan `akun-demo`,
   halaman masuk dan keluar.
2. `menu.py`, `dasar.html`, `_komponen.html`, `app.css`, `app.js`, beranda karyawan.
3. Beranda keempat peran lain dan halaman placeholder.
4. Halaman Akun & peran dan Integrasi modul.
5. Tes, pemeriksaan di browser, dan README cara menambah halaman modul.
