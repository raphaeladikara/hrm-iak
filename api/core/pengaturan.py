"""Alamat dan API key Finance dan CRM, disimpan di database dan diisi dari halaman Koneksi modul."""
import secrets

from core import db

KUNCI = ("FINANCE_URL", "FINANCE_API_KEY", "CRM_URL", "CRM_API_KEY", "HRM_API_KEY")


def semua():
    rows = db.semua("select kunci, nilai, diubah_pada from hrm.pengaturan_koneksi")
    return {r["kunci"]: r["nilai"] for r in rows}


def ambil(kunci):
    row = db.satu("select nilai from hrm.pengaturan_koneksi where kunci = %s", (kunci,))
    return row["nilai"] if row else None


def simpan(nilai, oleh):
    """Isian kosong menghapus pengaturan itu."""
    with db.transaksi() as conn:
        for kunci, isi in nilai.items():
            if kunci not in KUNCI:
                raise ValueError(kunci)
            isi = (isi or "").strip()
            if kunci.endswith("_URL"):
                isi = isi.rstrip("/")
            if isi:
                conn.execute("""insert into hrm.pengaturan_koneksi (kunci, nilai, diubah_oleh_id) values (%s, %s, %s)
                                on conflict (kunci) do update set nilai = excluded.nilai,
                                       diubah_oleh_id = excluded.diubah_oleh_id, diubah_pada = now()""",
                             (kunci, isi, oleh))
            else:
                conn.execute("delete from hrm.pengaturan_koneksi where kunci = %s", (kunci,))


def buat_api_key_hrm(oleh):
    """API key yang HRM bagikan ke Finance dan CRM. Membuat yang baru membatalkan yang lama."""
    kunci = "hrm_" + secrets.token_urlsafe(24)
    simpan({"HRM_API_KEY": kunci}, oleh)
    return kunci
