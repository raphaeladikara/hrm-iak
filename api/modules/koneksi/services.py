"""Halaman Koneksi modul (Admin sistem): koneksi dua arah HRM dengan Finance, CRM, dan SCM."""
from concurrent.futures import ThreadPoolExecutor

import requests

from core import mitra
from modules.integrasi import klien

UMUM = ["GET /api/v1/health", "GET /api/v1/employees", "GET /api/v1/employees/{employee_id}", "GET /api/v1/departments"]
INFO = {
    "FINANCE": {"guna": "Data karyawan dan pusat biaya; payroll: HRM mengirim rincian gaji, Finance membalas invoice",
                "boleh": UMUM + ["GET /api/v1/payroll/{payroll_id}"],
                "dipanggil": ["GET /api/v1/health", "POST /api/v1/payroll-requests",
                              "GET /api/v1/payroll-requests/{payroll_id}"]},
    "CRM": {"guna": "Data karyawan (teknisi, sales, CS) untuk penugasan; HRM mengambil nilai KPI",
            "boleh": UMUM, "dipanggil": ["GET /api/v1/health", "GET /api/v1/kpi?employee_id=&period="]},
    "SCM": {"guna": "Data karyawan (gudang, pengadaan) untuk PO dan penerimaan barang",
            "boleh": UMUM, "dipanggil": ["GET /api/v1/health (opsional, untuk status)"]},
}


def alamat_publik(cfg):
    """Alamat ngrok HRM yang sedang aktif, dibaca dari API lokal ngrok (port 4040) yang dinyalakan start.bat."""
    try:
        r = requests.get("http://127.0.0.1:4040/api/tunnels", timeout=1)
        for t in r.json().get("tunnels", []):
            if t.get("public_url", "").startswith("https://"):
                return {"url": t["public_url"], "aktif": True}
    except (requests.RequestException, ValueError):
        pass
    domain = cfg.get("NGROK_DOMAIN")
    return {"url": f"https://{domain}" if domain else None, "aktif": False}


def samarkan(nilai):
    return (nilai[:4] + "•" * 8 + nilai[-4:]) if nilai and len(nilai) > 10 else ("•" * 8 if nilai else "")


def ringkas(masuk, keluar, perlu_keluar):
    """Status satu kelompok: dua arah, sebagian, atau belum."""
    if masuk and (keluar or not perlu_keluar):
        return ("ok", "Tersambung")
    if masuk or keluar:
        return ("warn", "Sebagian")
    return ("", "Belum tersambung")


def isi_halaman(cfg):
    data = mitra.semua()
    alamat = alamat_publik(cfg)
    # Cek ketiga server sekaligus supaya halaman tidak menunggu 3 x batas waktu.
    with ThreadPoolExecutor(3) as ex:
        status = dict(zip(mitra.MODUL, ex.map(klien.cek, mitra.MODUL)))
    hasil = []
    for m in mitra.MODUL:
        row = data.get(m, {})
        keluar = status[m]["status"] == "ok"
        hasil.append({**INFO[m], "kode": m, "nama": mitra.NAMA[m], "api_key_hrm": row.get("api_key_hrm"),
                      "url": row.get("url") or "", "key_samar": samarkan(row.get("api_key_mereka")),
                      "status": status[m], "terakhir": row.get("terakhir_dipanggil"),
                      "endpoint_terakhir": row.get("endpoint_terakhir"),
                      "ringkas": ringkas(bool(row.get("terakhir_dipanggil")), keluar, m != "SCM")})
    return {"alamat": alamat, "mitra": hasil}
