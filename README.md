# HRM TelkoNusa

Modul HRM untuk Blueprint Integrasi TelkoNusa (UAS IAK). API-nya FastAPI dan databasenya
Supabase (PostgreSQL, schema `hrm`). Modul ini terhubung dengan CRM, SCM, dan Finance lewat
REST API dan webhook.

| Folder | Isi |
|---|---|
| `supabase/` | Skema database: 37 tabel di schema `hrm`, trigger, view, keamanan, data master. Jalankan `01` sampai `05` berurutan di SQL Editor (`06` hanya untuk demo). Lihat `supabase/README.md` |
| `api/` | API HRM (FastAPI + psycopg). Dijalankan di laptop dan dibuka ke internet lewat ngrok. Lihat `api/README.md` |

Folder `Dokumen/` (proposal, blueprint, ERD, rancangan, dan panduan integrasi) sengaja tidak
dimasukkan ke repo. Minta file-nya ke anggota kelompok kalau belum punya.

## Mulai cepat

```powershell
cd api
copy .env.example .env    # isi DATABASE_URL, JWT_SECRET, dan NGROK_DOMAIN
.\jalankan.ps1           # API + tunnel ngrok
```

Pakai `.\jalankan.ps1 -Lokal` kalau hanya ingin mencoba di laptop sendiri, lalu buka
`http://127.0.0.1:5000/docs`.

## Aturan

- Skema database hanya diubah lewat file SQL di `supabase/`. Tidak memakai Alembic atau
  `create_all`, supaya trigger, constraint, dan RLS tetap sama dengan rancangan.
- Semua tabel ada di schema `hrm`, bukan `public`. Di Table Editor Supabase, pilih schema `hrm`.
- File `.env` tidak boleh di-commit.
