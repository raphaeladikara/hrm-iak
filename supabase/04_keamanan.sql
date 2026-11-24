-- File 4 dari 6. Keamanan di Supabase.
--
-- Prinsip: browser / modul lain TIDAK pernah bicara langsung ke database.
-- Semua akses lewat API HRM (FastAPI), yang konek ke Postgres memakai role
-- khusus "hrm_app" (bukan anon key, bukan service_role key).
--
-- 1. Schema hrm ditutup untuk role anon & authenticated milik Supabase,
--    jadi REST/GraphQL bawaan Supabase tidak bisa membaca gaji, NIK, dll.
-- 2. RLS dinyalakan di semua tabel tanpa policy = tertutup total untuk
--    role yang tidak punya BYPASSRLS. Ini lapis kedua kalau suatu saat
--    schema hrm tidak sengaja di-expose di pengaturan Data API.
-- 3. Role hrm_app hanya boleh SELECT/INSERT/UPDATE (tanpa DELETE di tabel
--    audit & payroll) - dibuat terpisah di bagian bawah.
set search_path to hrm, public;

do $$
declare
  r record;
begin
  -- Tutup schema untuk role bawaan Supabase (dilewati kalau role tidak ada).
  if exists (select 1 from pg_roles where rolname = 'anon') then
    execute 'revoke all on schema hrm from anon';
    execute 'revoke all on all tables in schema hrm from anon';
    execute 'revoke all on all functions in schema hrm from anon';
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    execute 'revoke all on schema hrm from authenticated';
    execute 'revoke all on all tables in schema hrm from authenticated';
    execute 'revoke all on all functions in schema hrm from authenticated';
  end if;
  execute 'revoke all on schema hrm from public';
  execute 'revoke execute on all functions in schema hrm from public';

  -- Nyalakan RLS di semua tabel.
  for r in select tablename from pg_tables where schemaname = 'hrm' loop
    execute format('alter table hrm.%I enable row level security', r.tablename);
  end loop;
end $$;

-- Tabel yang dibuat nanti juga otomatis tertutup untuk anon/authenticated.
alter default privileges in schema hrm revoke all on tables from public;
alter default privileges in schema hrm revoke execute on functions from public;

-- Role untuk aplikasi API (FastAPI).
-- JANGAN jalankan apa adanya: ganti GANTI_DENGAN_PASSWORD_KUAT dengan
-- password acak (minimal 24 karakter), lalu hapus tanda komentar.
-- Connection string API: postgresql://hrm_app.<project-ref>:<password>@
--   aws-0-<region>.pooler.supabase.com:6543/postgres
-- (salin host persisnya dari Supabase > Connect > Transaction pooler)
-- create role hrm_app login password 'GANTI_DENGAN_PASSWORD_KUAT';
--
-- -- RLS tetap menyala; hrm_app diberi policy "boleh semua baris".
-- -- Pembatasan per pengguna (karyawan hanya melihat datanya sendiri)
-- -- dilakukan di API berdasarkan peran di JWT.
-- do $$
-- declare r record;
-- begin
--   for r in select tablename from pg_tables where schemaname = 'hrm' loop
--     execute format('create policy hrm_app_akses on hrm.%I for all to hrm_app using (true) with check (true)', r.tablename);
--   end loop;
-- end $$;
--
-- grant usage on schema hrm to hrm_app;
-- grant select, insert, update on all tables in schema hrm to hrm_app;
-- grant usage, select on all sequences in schema hrm to hrm_app;
-- grant execute on all functions in schema hrm to hrm_app;
-- -- Hapus data hanya untuk tabel transaksi yang memang boleh dibatalkan.
-- grant delete on hrm.pengguna_peran, hrm.jadwal_shift, hrm.detail_payroll,
--                 hrm.ringkasan_biaya to hrm_app;
-- -- Catatan event & idempotensi adalah jejak audit: tidak boleh diubah isinya
-- -- kecuali status pengirimannya.
-- revoke update on hrm.catatan_event, hrm.idempotensi_api from hrm_app;
-- grant update (status_proses, jumlah_percobaan, coba_lagi_pada, pesan_galat, diproses_pada)
--   on hrm.catatan_event to hrm_app;
-- alter role hrm_app set search_path = hrm, public;
-- alter role hrm_app set timezone = 'Asia/Jakarta';
