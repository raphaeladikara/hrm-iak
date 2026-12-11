"""Panggilan HRM ke API Finance (payroll) dan CRM (KPI).

Alamat dan API key diisi Admin sistem di halaman Koneksi modul. Setiap panggilan membawa
Authorization: Bearer <API key dari kelompok itu>.
"""
import time

import requests

from core import pengaturan
from core.errors import ApiError

NAMA = {"FINANCE": "Finance", "CRM": "CRM"}
# Akun ngrok gratis menampilkan halaman peringatan kalau header ini tidak ada.
HEADER_NGROK = {"ngrok-skip-browser-warning": "1"}
BATAS_DETIK = 10


def panggil(modul, metode, jalur, **kwargs):
    nama = NAMA[modul]
    url = pengaturan.ambil(f"{modul}_URL")
    if not url:
        raise ApiError(503, "PARTNER_NOT_CONFIGURED", f"Alamat API {nama} belum diisi di halaman Koneksi modul")
    headers = dict(HEADER_NGROK)
    kunci = pengaturan.ambil(f"{modul}_API_KEY")
    if kunci:
        headers["Authorization"] = f"Bearer {kunci}"
    try:
        r = requests.request(metode, url + jalur, headers=headers, timeout=BATAS_DETIK, **kwargs)
    except requests.RequestException:
        raise ApiError(503, "PARTNER_UNAVAILABLE", f"Server {nama} tidak bisa dihubungi. Pastikan ngrok mereka menyala.")
    if r.status_code in (401, 403):
        raise ApiError(502, "PARTNER_AUTH_FAILED", f"{nama} menolak API key HRM (HTTP {r.status_code})")
    if r.status_code == 404:
        raise ApiError(404, "PARTNER_NOT_FOUND", f"{nama} menjawab: data tidak ditemukan (HTTP 404)")
    if r.status_code >= 400:
        raise ApiError(502, "PARTNER_ERROR", f"{nama} menjawab HTTP {r.status_code}")
    try:
        return r.json() if r.content else {}
    except ValueError:
        raise ApiError(502, "PARTNER_ERROR", f"Jawaban {nama} bukan JSON. Cek alamat API-nya.")


def cek(modul):
    """Untuk halaman Koneksi: apakah server mereka menjawab GET /api/v1/health."""
    mulai = time.perf_counter()
    try:
        panggil(modul, "GET", "/api/v1/health")
    except ApiError as e:
        return {"status": "belum" if e.code == "PARTNER_NOT_CONFIGURED" else "putus", "teks": e.message}
    return {"status": "ok", "teks": "Tersambung", "ms": round((time.perf_counter() - mulai) * 1000)}


def kirim_rincian_payroll(rincian):
    """POST /api/v1/payroll-requests milik Finance. Isinya rincian pembayaran per karyawan."""
    return panggil("FINANCE", "POST", "/api/v1/payroll-requests", json=rincian)


def ambil_invoice_payroll(kode_periode):
    """GET /api/v1/payroll-requests/{kode} milik Finance -> {invoice_no, invoice_date, amount, status}."""
    return panggil("FINANCE", "GET", f"/api/v1/payroll-requests/{kode_periode}")


def ambil_kpi(karyawan_id, periode):
    """GET /api/v1/kpi?employee_id=&period= milik CRM -> {score, kpi_id}."""
    return panggil("CRM", "GET", "/api/v1/kpi", params={"employee_id": karyawan_id, "period": periode})
