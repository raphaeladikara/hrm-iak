-- File 6 dari 6 (OPSIONAL, untuk demo). Karyawan dan payroll contoh,
-- termasuk Rina (EMP-0042) dari contoh perhitungan di blueprint.
-- Jangan dijalankan di database produksi.
set search_path to hrm, public;

insert into hrm.karyawan (karyawan_id, nama_lengkap, jabatan_id, area_id, atasan_id,
                          email_kantor, tgl_masuk, status_kerja, gaji_pokok, status_ptkp,
                          nama_bank, nomor_rekening)
select v.id, v.nama, j.jabatan_id, a.area_id, v.atasan, v.email, v.masuk::date, 'AKTIF',
       v.gaji, v.ptkp, 'BANK CONTOH', v.rek
  from (values
    ('EMP-0001', 'Hendra Wijaya',   'Direktur Utama',         'AREA-JKT-HQ',  null,       'hendra@telkonusa.test', '2020-01-02', 30000000, 'K/2',  '0000000001'),
    ('EMP-0002', 'Sari Lestari',    'Manajer HR',             'AREA-JKT-HQ',  'EMP-0001', 'sari@telkonusa.test',   '2021-03-01', 15000000, 'K/1',  '0000000002'),
    ('EMP-0003', 'Dimas Pratama',   'Staf Payroll',           'AREA-JKT-HQ',  'EMP-0002', 'dimas@telkonusa.test',  '2022-07-01',  7000000, 'TK/0', '0000000003'),
    ('EMP-0004', 'Maya Anggraini',  'Manajer Keuangan',       'AREA-JKT-HQ',  'EMP-0001', 'maya@telkonusa.test',   '2021-02-01', 15000000, 'K/0',  '0000000004'),
    ('EMP-0005', 'Fajar Nugroho',   'Staf AP',                'AREA-JKT-HQ',  'EMP-0004', 'fajar@telkonusa.test',  '2023-01-09',  6500000, 'TK/0', '0000000005'),
    ('EMP-0006', 'Agus Setiawan',   'Manajer SCM',            'GDG-BDG',      'EMP-0001', 'agus@telkonusa.test',   '2021-05-03', 14000000, 'K/1',  '0000000006'),
    ('EMP-0007', 'Teguh Saputra',   'Supervisor Operasional', 'AREA-JKT-SEL', 'EMP-0001', 'teguh@telkonusa.test',  '2022-01-03',  9000000, 'K/0',  '0000000007'),
    ('EMP-0008', 'Dewi Kartika',    'Staf Pengadaan',         'GDG-BDG',      'EMP-0006', 'dewi@telkonusa.test',   '2023-04-03',  6000000, 'TK/0', '0000000008'),
    ('EMP-0042', 'Rina Marlina',   'Teknisi Lapangan',       'AREA-JKT-SEL', 'EMP-0007', 'rina@telkonusa.test',   '2024-08-01',  5000000, 'TK/0', '0000000042')
  ) as v(id, nama, jabatan, area, atasan, email, masuk, gaji, ptkp, rek)
  join hrm.jabatan j on j.nama_jabatan = v.jabatan
  join hrm.area_kerja a on a.kode = v.area;

insert into hrm.sertifikat (karyawan_id, jenis_sertifikat, nama_sertifikat, nomor_sertifikat, tgl_terbit, tgl_kedaluwarsa)
values ('EMP-0042', 'K3_KETINGGIAN', 'K3 Bekerja di Ketinggian', 'K3H-2025-0042', '2025-01-15', '2028-01-15'),
       ('EMP-0042', 'FIBER_OPTIK',   'Teknisi Fiber Optik',      'FO-2025-0042',  '2025-02-10', '2027-02-10');

insert into hrm.jadwal_shift (karyawan_id, shift_id, tanggal, lokasi_tugas)
select 'EMP-0042', s.shift_id, date '2026-11-24', 'WO-000123'
  from hrm.shift s where s.kode = 'SFT-PAGI';

-- Payroll PAY-2026-11 untuk Rina, angka persis contoh blueprint.
insert into hrm.periode_payroll (kode_periode, periode_mulai, periode_akhir, tgl_bayar_rencana, dibuat_oleh_id)
values ('PAY-2026-11', '2026-10-21', '2026-11-20', '2026-11-28', 'EMP-0003');

insert into hrm.payroll_karyawan (periode_payroll_id, karyawan_id, departemen_id, gaji_pokok_snapshot,
                                  status_ptkp_snapshot, hari_kerja, hari_hadir,
                                  total_pendapatan, total_potongan, total_beban_perusahaan, gaji_bersih,
                                  status_perhitungan)
select p.periode_payroll_id, k.karyawan_id, j.departemen_id, k.gaji_pokok, k.status_ptkp, 22, 20,
       6760115, 327906, 614400, 6432209, 'CALCULATED'
  from hrm.periode_payroll p, hrm.karyawan k join hrm.jabatan j using (jabatan_id)
 where p.kode_periode = 'PAY-2026-11' and k.karyawan_id = 'EMP-0042';

insert into hrm.detail_payroll (payroll_karyawan_id, komponen_id, nominal, kuantitas, tarif, dasar_perhitungan, keterangan)
select pk.payroll_karyawan_id, kg.komponen_id, v.nominal, v.qty, v.tarif, v.dasar, v.ket
  from (values
    ('GAJI_POKOK',      5000000, null::numeric, null::numeric, null::bigint, null),
    ('TUNJ_JABATAN',    1000000, null, null, null, null),
    ('TRANSPORT_MAKAN',  500000, 20,   25000,  null,    '20 hari hadir tepat waktu'),
    ('LEMBUR',           260115, 4,    34682,  6000000, '1 jam x 1,5 + 3 jam x 2'),
    ('BPJS_KES_KRY',      60000, null, 0.01,   6000000, null),
    ('JHT_KRY',          120000, null, 0.02,   6000000, null),
    ('JP_KRY',            60000, null, 0.01,   6000000, null),
    ('PPH21',             87906, null, 0.0125, 7032515, 'TER bulanan TK/0'),
    ('BPJS_KES_PRSH',    240000, null, 0.04,   6000000, null),
    ('JHT_PRSH',         222000, null, 0.037,  6000000, null),
    ('JP_PRSH',          120000, null, 0.02,   6000000, null),
    ('JKK',               14400, null, 0.0024, 6000000, null),
    ('JKM',               18000, null, 0.003,  6000000, null)
  ) as v(kode, nominal, qty, tarif, dasar, ket)
  join hrm.komponen_gaji kg on kg.kode_komponen = v.kode
  cross join hrm.payroll_karyawan pk
  join hrm.periode_payroll p using (periode_payroll_id)
 where p.kode_periode = 'PAY-2026-11' and pk.karyawan_id = 'EMP-0042';

update hrm.periode_payroll
   set status_periode = 'CALCULATED', dihitung_oleh_id = 'EMP-0003'
 where kode_periode = 'PAY-2026-11';

select hrm.fn_susun_ringkasan_biaya(periode_payroll_id)
  from hrm.periode_payroll where kode_periode = 'PAY-2026-11';

-- Staf HR untuk akun demo dashboard. Aman dijalankan ulang di database yang sudah terisi.
insert into hrm.karyawan (karyawan_id, nama_lengkap, jabatan_id, area_id, atasan_id, email_kantor,
                          tgl_masuk, status_kerja, gaji_pokok, status_ptkp, nama_bank, nomor_rekening)
select 'EMP-0010', 'Lina Rahma', j.jabatan_id, a.area_id, 'EMP-0002', 'lina@telkonusa.test',
       date '2023-06-01', 'AKTIF', 6500000, 'TK/0', 'BANK CONTOH', '0000000010'
  from hrm.jabatan j, hrm.area_kerja a
 where j.nama_jabatan = 'Staf HR' and a.kode = 'AREA-JKT-HQ'
on conflict (karyawan_id) do nothing;
