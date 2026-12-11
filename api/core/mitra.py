"""Koneksi HRM dengan Finance, CRM, dan SCM. Satu baris hrm.koneksi_mitra per kelompok, diisi di halaman Koneksi modul.

  api_key_hrm      key yang HRM berikan ke kelompok itu; mereka kirim sebagai Authorization: Bearer <key>
  url              alamat ngrok aplikasi mereka; HRM memanggil API mereka di sini
  api_key_mereka   key dari aplikasi mereka; HRM kirim sebagai Authorization: Bearer <key>
"""
import secrets

from core import db

MODUL = ("FINANCE", "CRM", "SCM")
NAMA = {"FINANCE": "Finance", "CRM": "CRM", "SCM": "SCM"}


def semua():
    rows = db.semua("select * from hrm.koneksi_mitra")
    return {r["modul"]: r for r in rows}


def ambil(modul):
    return db.satu("select * from hrm.koneksi_mitra where modul = %s", (modul,)) or {}


def simpan(modul, url, api_key_mereka, oleh):
    """api_key_mereka None = key lama tetap dipakai, "" = dihapus."""
    url = (url or "").strip().rstrip("/") or None
    if api_key_mereka is None:
        db.satu("""update hrm.koneksi_mitra set url = %s, diubah_oleh_id = %s, diubah_pada = now()
                    where modul = %s returning 1""", (url, oleh, modul))
    else:
        db.satu("""update hrm.koneksi_mitra set url = %s, api_key_mereka = %s, diubah_oleh_id = %s, diubah_pada = now()
                    where modul = %s returning 1""", (url, api_key_mereka.strip() or None, oleh, modul))


def buat_api_key_hrm(modul, oleh):
    """Key baru untuk satu kelompok. Key lama kelompok itu langsung tidak berlaku."""
    kunci = f"hrm_{modul.lower()}_" + secrets.token_urlsafe(24)
    db.satu("""update hrm.koneksi_mitra set api_key_hrm = %s, diubah_oleh_id = %s, diubah_pada = now()
                where modul = %s returning 1""", (kunci, oleh, modul))
    return kunci


def kenali(kunci):
    """Kelompok pemilik API key HRM ini, atau None."""
    row = db.satu("select modul from hrm.koneksi_mitra where api_key_hrm = %s", (kunci,)) if kunci else None
    return row["modul"] if row else None


def catat_log(arah, modul, metode, endpoint, status_http=None, durasi_ms=None, keterangan=None):
    """Satu baris log koneksi. Log lebih dari 14 hari dibuang sesekali supaya tabel tidak membengkak."""
    db.satu("""insert into hrm.log_koneksi (arah, modul, metode, endpoint, status_http, durasi_ms, keterangan)
               values (%s, %s, %s, %s, %s, %s, %s) returning log_id""",
            (arah, modul, metode, endpoint[:300], status_http, durasi_ms, (keterangan or None) and keterangan[:300]))


def log_terbaru(modul=None, arah=None, batas=60):
    if secrets.randbelow(20) == 0:
        db.satu("delete from hrm.log_koneksi where waktu < now() - interval '14 days' returning 1")
    return db.semua("""select * from hrm.log_koneksi
                        where (%(m)s::text is null or modul = %(m)s) and (%(a)s::text is null or arah = %(a)s)
                        order by log_id desc limit %(n)s""", {"m": modul, "a": arah, "n": batas})


def catat_panggilan(modul, endpoint):
    db.satu("""update hrm.koneksi_mitra set terakhir_dipanggil = now(), endpoint_terakhir = %s
                where modul = %s returning 1""", (endpoint, modul))
