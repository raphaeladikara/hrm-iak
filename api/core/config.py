import os

from dotenv import load_dotenv


def muat_config():
    """Hanya pengaturan aplikasi sendiri. Alamat dan API key Finance/CRM disimpan di database
    (halaman Koneksi modul), jadi tidak perlu mengubah .env saat menyambung ke kelompok lain."""
    load_dotenv()
    cfg = {
        "DATABASE_URL": os.environ["DATABASE_URL"],
        "DB_POOL_MAX": int(os.getenv("DB_POOL_MAX", "5")),
        # Kunci tanda tangan cookie sesi dashboard
        "JWT_SECRET": os.environ["JWT_SECRET"],
        "JWT_MENIT": int(os.getenv("JWT_MENIT", "60")),
        # Domain ngrok tetap (opsional). Kalau kosong, alamat dibaca dari ngrok yang sedang menyala.
        "NGROK_DOMAIN": (os.getenv("NGROK_DOMAIN") or "").strip().removeprefix("https://").rstrip("/") or None,
        # Tanggal kerja tetap untuk demo dan tes (YYYY-MM-DD). Kosong = tanggal hari ini.
        "HARI_DEMO": os.getenv("HARI_DEMO") or None,
        # DEMO=1 menampilkan daftar akun demo di halaman masuk.
        "DEMO": os.getenv("DEMO", "0") == "1",
        "DEMO_PASSWORD": os.getenv("DEMO_PASSWORD") or None,
    }
    if len(cfg["JWT_SECRET"]) < 32:
        raise RuntimeError("JWT_SECRET minimal 32 karakter")
    return cfg
