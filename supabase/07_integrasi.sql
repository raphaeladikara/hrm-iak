-- 07 Integrasi sederhana: hanya payroll ke Finance dan KPI dari CRM.
-- Dijalankan sesudah 01-06, juga di Supabase yang sudah berjalan. Aman dijalankan berulang.
--
--   pengaturan_koneksi  alamat dan API key Finance/CRM, diisi Admin sistem di halaman Koneksi
--   tagihan_payroll     rincian pembayaran gaji yang dikirim ke Finance dan invoice balasannya
set search_path to hrm, public;

-- Event otomatis ke modul lain (webhook) tidak dipakai lagi.
drop trigger if exists trg_event_karyawan on hrm.karyawan;
drop trigger if exists trg_event_cuti on hrm.cuti;
drop trigger if exists trg_event_offboarding on hrm.offboarding;
drop trigger if exists trg_event_payroll on hrm.periode_payroll;

create table if not exists hrm.pengaturan_koneksi (
  kunci text primary key check (kunci in ('FINANCE_URL', 'FINANCE_API_KEY', 'CRM_URL', 'CRM_API_KEY', 'HRM_API_KEY')),
  nilai text not null,
  diubah_oleh_id text null references hrm.karyawan (karyawan_id),
  diubah_pada timestamptz not null default now()
);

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
  foreach t in array array['pengaturan_koneksi', 'tagihan_payroll'] loop
    execute format('alter table hrm.%I enable row level security', t);
    if exists (select 1 from pg_roles where rolname = 'anon') then
      execute format('revoke all on hrm.%I from anon', t);
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      execute format('revoke all on hrm.%I from authenticated', t);
    end if;
  end loop;
end $$;
