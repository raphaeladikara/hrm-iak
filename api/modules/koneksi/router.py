"""Halaman Koneksi modul (Admin sistem): sambungkan HRM ke Finance, CRM, dan SCM lewat ngrok."""
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from core import mitra
from modules.integrasi import klien
from web.akses import butuh_menu, cek_csrf
from web.tampilan import alihkan, render, templates

from . import services

router = APIRouter(include_in_schema=False)


def _modul(m, p):
    # Semua role HR boleh melihat status; membuat key dan mengubah isian hanya Admin sistem.
    if "ADMIN_SISTEM" not in p.peran:
        raise HTTPException(403)
    if m not in mitra.MODUL:
        raise HTTPException(404)
    return m


def _saring(log, arah):
    return (log if log in mitra.MODUL else None), (arah if arah in ("MASUK", "KELUAR") else None)


@router.get("/koneksi")
async def koneksi(request: Request, log: str = "", arah: str = "", p=Depends(butuh_menu("koneksi"))):
    # Cek server kelompok lain memanggil jaringan, jadi dijalankan di thread supaya API tidak tertahan.
    isi = await run_in_threadpool(services.isi_halaman, request.app.state.cfg)
    m, a = _saring(log, arah)
    baris = await run_in_threadpool(mitra.log_terbaru, m, a)
    return render(request, "koneksi.html", aktif="koneksi", boleh_atur="ADMIN_SISTEM" in p.peran,
                  log=baris, saring_modul=m, saring_arah=a, **isi)


@router.get("/koneksi/log")
def log_saja(request: Request, log: str = "", arah: str = "", p=Depends(butuh_menu("koneksi"))):
    """Potongan tabel log untuk dimuat ulang otomatis, tanpa mengecek server kelompok lain."""
    m, a = _saring(log, arah)
    return templates.TemplateResponse(request, "_log_koneksi_isi.html", {"log": mitra.log_terbaru(m, a)})


@router.post("/koneksi/{m}/api-key")
def buat_api_key(request: Request, m: str, csrf: str = Form(""), p=Depends(butuh_menu("koneksi"))):
    cek_csrf(request, csrf)
    m = _modul(m, p)
    mitra.buat_api_key_hrm(m, p.karyawan_id)
    return alihkan(f"/koneksi#k-{m}", f"API key HRM untuk {mitra.NAMA[m]} dibuat. Salin paket koneksinya dan kirim ke mereka.")


@router.post("/koneksi/{m}")
async def simpan(request: Request, m: str, url: str = Form(""), api_key: str = Form(""), hapus_key: str = Form(""),
                 csrf: str = Form(""), p=Depends(butuh_menu("koneksi"))):
    cek_csrf(request, csrf)
    m = _modul(m, p)
    url = url.strip()
    if url and not url.startswith(("http://", "https://")):
        return alihkan(f"/koneksi#k-{m}", "Alamat harus diawali https:// (contoh https://finance-xxx.ngrok-free.app).")
    # API key yang tidak diketik ulang tetap dipakai; centang hapus untuk mengosongkannya.
    key = "" if hapus_key else (api_key if api_key.strip() else None)
    await run_in_threadpool(mitra.simpan, m, url, key, p.karyawan_id)
    # Langsung dites supaya admin tahu sambungannya jalan atau tidak.
    hasil = await run_in_threadpool(klien.cek, m)
    nama = mitra.NAMA[m]
    if hasil["status"] == "ok":
        return alihkan(f"/koneksi#k-{m}", f"Koneksi {nama} disimpan dan tersambung ({hasil['ms']} ms).")
    if hasil["status"] == "belum":
        return alihkan(f"/koneksi#k-{m}", f"Koneksi {nama} disimpan.")
    return alihkan(f"/koneksi#k-{m}", f"Koneksi {nama} disimpan, tapi belum tersambung: {hasil['teks']}")
