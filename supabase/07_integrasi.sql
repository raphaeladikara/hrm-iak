-- 07 Integrasi: data karyawan untuk Finance, CRM, SCM; payroll ke Finance; KPI dari CRM.
-- Dijalankan sesudah 01-06, juga di Supabase yang sudah berjalan. Aman dijalankan berulang.
--
--   koneksi_mitra       alamat dan API key Finance, CRM, SCM (dua arah), diisi Admin sistem di halaman Koneksi
--   tagihan_payroll     rincian pembayaran gaji yang dikirim ke Finance dan invoice balasannya
--   log_koneksi         setiap panggilan API dua arah (kelompok lain ke HRM, HRM ke kelompok lain)
set search_path to hrm, public;

-- Event otomatis ke modul lain (webhook) tidak dipakai lagi.
drop trigger if exists trg_event_karyawan on hrm.karyawan;
drop trigger if exists trg_event_cuti on hrm.cuti;
drop trigger if exists trg_event_offboarding on hrm.offboarding;
drop trigger if exists trg_event_payroll on hrm.periode_payroll;

-- Satu baris per kelompok. api_key_hrm: key yang HRM berikan ke mereka (dipakai memanggil API HRM).
-- url dan api_key_mereka: alamat ngrok dan key aplikasi mereka (dipakai HRM memanggil mereka).
drop table if exists hrm.pengaturan_koneksi;
create table if not exists hrm.koneksi_mitra (
  modul text primary key check (modul in ('FINANCE', 'CRM', 'SCM')),
  api_key_hrm text null unique,
  url text null,
  api_key_mereka text null,
  terakhir_dipanggil timestamptz null,
  endpoint_terakhir text null,
  diubah_oleh_id text null references hrm.karyawan (karyawan_id),
  diubah_pada timestamptz not null default now()
);
insert into hrm.koneksi_mitra (modul) values ('FINANCE'), ('CRM'), ('SCM') on conflict do nothing;

create table if not exists hrm.log_koneksi (
  log_id bigint generated always as identity primary key,
  waktu timestamptz not null default now(),
  arah text not null check (arah in ('MASUK', 'KELUAR')),
  modul text null check (modul in ('FINANCE', 'CRM', 'SCM')),
  metode text not null,
  endpoint text not null,
  status_http integer null,
  durasi_ms integer null,
  keterangan text null
);
create index if not exists log_koneksi_waktu on hrm.log_koneksi (waktu desc);

create table if not exists hrm.tagihan_payroll (
  periode_payroll_id integer primary key references hrm.periode_payroll (periode_payroll_id),
  dikirim_oleh_id text not null references hrm.karyawan (karyawan_id),
  dikirim_pada timestamptz not null default now(),
  total_dibayar bigint not null check (total_dibayar >= 0),
  jumlah_karyawan integer not null check (jumlah_karyawan > 0),
  no_invoice text null,
  tgl_invoice date null,
  nominal_invoice bigint null,
  status_invoice text null check (status_invoice in ('ISSUED', 'PAID')),
  invoice_diambil_pada timestamptz null,
  dilunasi_oleh_id text null references hrm.karyawan (karyawan_id),
  dilunasi_pada timestamptz null
);

do $$
declare
  t text;
begin
  foreach t in array array['koneksi_mitra', 'tagihan_payroll', 'log_koneksi'] loop
    execute format('alter table hrm.%I enable row level security', t);
    if exists (select 1 from pg_roles where rolname = 'anon') then
      execute format('revoke all on hrm.%I from anon', t);
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      execute format('revoke all on hrm.%I from authenticated', t);
    end if;
  end loop;
end $$;
