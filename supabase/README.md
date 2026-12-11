# Database HRMS TelkoNusa di Supabase

## Urutan menjalankan

Buka Supabase, pilih **SQL Editor**, lalu jalankan file satu per satu sesuai urutan:

| File | Isi | Wajib? |
|---|---|---|
| `01_skema.sql` | 37 tabel di schema `hrm`, constraint, index | Ya |
| `02_aturan_dan_trigger.sql` | Pemisahan tugas, alur status payroll, kunci payroll setelah disetujui | Ya |
| `03_view_dan_fungsi.sql` | View dan fungsi (ringkasan payroll, rantai penyetuju, kehadiran) | Ya |
| `04_keamanan.sql` | Menutup schema `hrm` dari `anon` dan `authenticated`, menyalakan RLS di semua tabel | Ya |
| `05_data_master.sql` | Departemen, jabatan, area, shift, jenis cuti, komponen gaji, matriks approval | Ya |
| `06_data_contoh.sql` | Data karyawan contoh dan payroll Rina (EMP-0042) dari blueprint | Untuk demo saja |
| `07_integrasi.sql` | Tabel `log_koneksi` (setiap panggilan API dua arah, disimpan 14 hari), tabel `koneksi_mitra` (satu baris per Finance, CRM, SCM: API key HRM untuk mereka, alamat dan key mereka, kapan terakhir mereka memanggil HRM) dan `tagihan_payroll` (rincian yang dikirim ke Finance dan invoice-nya). Mematikan trigger event lama. Aman dijalankan berulang | Ya |

Semua file sudah dites berurutan di PostgreSQL (PGlite). Hasil payroll Rina sama dengan
contoh blueprint: bruto 6.760.115, gaji bersih 6.432.209, total biaya perusahaan 7.374.515.

## Alur payroll dengan Finance

| Langkah | Tabel |
|---|---|
| Kirim rincian ke Finance | `hrm.tagihan_payroll` (total, jumlah karyawan, pengirim) |
| Ambil invoice | `hrm.tagihan_payroll.no_invoice`; status periode `HR_APPROVED` → `FINANCE_APPROVED` |
| Tandai lunas | `hrm.hasil_transfer_gaji` (BERHASIL, ref = nomor invoice), `hrm.slip_gaji` (TERBIT); status → `PAID` |

## Gambar ERD

`gambar_erd.py` membaca `01_skema.sql` lalu menggambar ulang `../Dokumen/ERD HRM (revisi 2).pdf`.
Kalau skema diubah, jalankan perintah berikut supaya ERD tetap sama dengan database:

    py gambar_erd.py 01_skema.sql "../Dokumen/ERD HRM (revisi 2).pdf"
