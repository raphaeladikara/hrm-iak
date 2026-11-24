# HRM TelkoNusa

Modul HRM untuk Blueprint Integrasi TelkoNusa (UAS IAK). API-nya FastAPI dan databasenya
Supabase (PostgreSQL, schema `hrm`). Modul ini terhubung dengan CRM, SCM, dan Finance lewat
REST API dan webhook.

| Folder | Isi |
|---|---|
| `supabase/` | Skema database: 37 tabel di schema `hrm`, trigger, view, keamanan, data master. Jalankan `01` sampai `05` berurutan di SQL Editor (`06` hanya untuk demo). Lihat `supabase/README.md` |
| `api/` | API HRM (FastAPI + psycopg). Cara menjalankan dan deploy ke Render ada di `api/README.md` |

Folder `Dokumen/` (proposal, blueprint, ERD, rancangan, dan panduan integrasi) sengaja tidak
dimasukkan ke repo. Minta file-nya ke anggota kelompok kalau belum punya.

## Mulai cepat

```powershell
cd api
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env    # isi DATABASE_URL dan JWT_SECRET
.venv\Scripts\uvicorn app:app --port 5000
```

Buka `http://localhost:5000/docs`.

## Aturan

- Skema database hanya diubah lewat file SQL di `supabase/`. Tidak memakai Alembic atau
  `create_all`, supaya trigger, constraint, dan RLS tetap sama dengan rancangan.
- Semua tabel ada di schema `hrm`, bukan `public`. Di Table Editor Supabase, pilih schema `hrm`.
- File `.env` tidak boleh di-commit.
