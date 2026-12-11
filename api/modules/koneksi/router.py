"""Halaman Koneksi modul (Admin sistem): apakah HRM sedang tersambung ke CRM, SCM, dan Finance."""
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from modules.integrasi.outbox import MODUL
from web.akses import butuh_menu, cek_csrf
from web.tampilan import alihkan, render

from . import services

router = APIRouter(include_in_schema=False)


@router.get("/koneksi")
async def koneksi(request: Request, p=Depends(butuh_menu("koneksi"))):
    # Pengecekan memanggil server kelompok lain, jadi dijalankan di thread supaya API tidak tertahan.
    modul = await run_in_threadpool(services.status_modul, request.app)
    alamat = await run_in_threadpool(services.alamat_publik, request.app.state.cfg)
    return render(request, "koneksi.html", aktif="koneksi", modul=modul, alamat=alamat,
                  outbox=request.app.state.cfg.get("OUTBOX_OTOMATIS"))


@router.post("/koneksi/{m}/uji")
async def uji_webhook(request: Request, m: str, csrf: str = Form(""), p=Depends(butuh_menu("koneksi"))):
    cek_csrf(request, csrf)
    if m not in MODUL:
        raise HTTPException(404)
    pesan = await run_in_threadpool(services.kirim_event_uji, request.app.state.cfg, m)
    return alihkan("/koneksi", pesan)
