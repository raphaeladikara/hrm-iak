"""Halaman Koneksi modul (Admin sistem): alamat ngrok HRM, API key HRM, dan isian alamat Finance/CRM."""
import requests

from core import pengaturan
from modules.integrasi import klien

MITRA = {
    "FINANCE": {"nama": "Finance", "guna": "Payroll: HRM mengirim rincian gaji, Finance membalas invoice",
                "dipanggil": ["POST /api/v1/payroll-requests", "GET /api/v1/payroll-requests/{payroll_id}"]},
    "CRM": {"nama": "CRM", "guna": "KPI: HRM mengambil nilai KPI karyawan untuk penilaian kinerja",
            "dipanggil": ["GET /api/v1/kpi?employee_id=&period="]},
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


def isi_halaman(cfg, cek=True):
    atur = pengaturan.semua()
    mitra = []
    for m, info in MITRA.items():
        mitra.append({**info, "kode": m, "url": atur.get(f"{m}_URL", ""),
                      "key_samar": samarkan(atur.get(f"{m}_API_KEY")),
                      "status": klien.cek(m) if cek else None})
    return {"alamat": alamat_publik(cfg), "api_key": atur.get("HRM_API_KEY"), "mitra": mitra}
