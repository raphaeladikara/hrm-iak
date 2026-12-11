"""Halaman Koneksi modul (Admin sistem): sambungkan HRM ke Finance dan CRM lewat ngrok."""
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from core import pengaturan
from web.akses import butuh_menu, cek_csrf
from web.tampilan import alihkan, render

from . import services

router = APIRouter(include_in_schema=False)


@router.get("/koneksi")
async def koneksi(request: Request, p=Depends(butuh_menu("koneksi"))):
    # Cek server Finance/CRM memanggil jaringan, jadi dijalankan di thread supaya API tidak tertahan.
    isi = await run_in_threadpool(services.isi_halaman, request.app.state.cfg)
    return render(request, "koneksi.html", aktif="koneksi", **isi)


@router.post("/koneksi/api-key")
def buat_api_key(request: Request, csrf: str = Form(""), p=Depends(butuh_menu("koneksi"))):
    cek_csrf(request, csrf)
    pengaturan.buat_api_key_hrm(p.karyawan_id)
    return alihkan("/koneksi", "API key HRM baru dibuat. Bagikan ke Finance; key lama tidak berlaku lagi.")


@router.post("/koneksi/{m}")
def simpan(request: Request, m: str, url: str = Form(""), api_key: str = Form(""), hapus_key: str = Form(""),
           csrf: str = Form(""), p=Depends(butuh_menu("koneksi"))):
    cek_csrf(request, csrf)
    if m not in services.MITRA:
        raise HTTPException(404)
    url = url.strip()
    if url and not url.startswith(("http://", "https://")):
        return alihkan("/koneksi", "Alamat harus diawali https:// (contoh https://finance-xxx.ngrok-free.app).")
    nilai = {f"{m}_URL": url}
    # API key yang tidak diketik ulang tetap dipakai; centang hapus untuk mengosongkannya.
    if api_key.strip() or hapus_key:
        nilai[f"{m}_API_KEY"] = api_key
    pengaturan.simpan(nilai, p.karyawan_id)
    return alihkan("/koneksi", f"Koneksi {services.MITRA[m]['nama']} disimpan.")
