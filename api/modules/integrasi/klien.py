"""Panggilan HRM ke API Finance (payroll), CRM (KPI), dan health check ketiga kelompok.

Alamat dan API key diisi Admin sistem di halaman Koneksi modul. Setiap panggilan membawa
Authorization: Bearer <API key dari kelompok itu>.
"""
import time

import requests

from core import mitra
from core.errors import ApiError

# Akun ngrok gratis menampilkan halaman peringatan kalau header ini tidak ada.
HEADER_NGROK = {"ngrok-skip-browser-warning": "1"}
BATAS_DETIK = 10


def panggil(modul, metode, jalur, **kwargs):
    """Panggil API kelompok lain. Setiap percobaan dicatat di log koneksi (berhasil atau gagal)."""
    mulai = time.perf_counter()
    status, ket = None, None
    try:
        hasil, status = _panggil(modul, metode, jalur, **kwargs)
        return hasil
    except ApiError as e:
        status, ket = getattr(e, "status_http", None), e.message
        raise
    finally:
        if ket is None or "belum diisi" not in ket:
            try:
                mitra.catat_log("KELUAR", modul, metode, jalur.split("?")[0], status,
                                round((time.perf_counter() - mulai) * 1000), ket)
            except Exception:  # log tidak boleh menggagalkan panggilan
                pass


def _panggil(modul, metode, jalur, **kwargs):
    nama = mitra.NAMA[modul]
    m = mitra.ambil(modul)
    url = m.get("url")
    if not url:
        raise ApiError(503, "PARTNER_NOT_CONFIGURED", f"Alamat API {nama} belum diisi di halaman Koneksi modul")
    headers = dict(HEADER_NGROK)
    kunci = m.get("api_key_mereka")
    if kunci:
        headers["Authorization"] = f"Bearer {kunci}"
    try:
        r = requests.request(metode, url + jalur, headers=headers, timeout=BATAS_DETIK, **kwargs)
    except requests.RequestException:
        raise ApiError(503, "PARTNER_UNAVAILABLE", f"Server {nama} tidak bisa dihubungi. Pastikan ngrok mereka menyala.")
    galat = None
    if r.status_code in (401, 403):
        galat = ApiError(502, "PARTNER_AUTH_FAILED", f"{nama} menolak API key HRM (HTTP {r.status_code})")
    elif r.status_code == 404:
        galat = ApiError(404, "PARTNER_NOT_FOUND", f"{nama} menjawab: data tidak ditemukan (HTTP 404)")
    elif r.status_code >= 400:
        galat = ApiError(502, "PARTNER_ERROR", f"{nama} menjawab HTTP {r.status_code}")
    if galat:
        galat.status_http = r.status_code
        raise galat
    try:
        return (r.json() if r.content else {}), r.status_code
    except ValueError:
        galat = ApiError(502, "PARTNER_ERROR", f"Jawaban {nama} bukan JSON. Cek alamat API-nya.")
        galat.status_http = r.status_code
        raise galat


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
