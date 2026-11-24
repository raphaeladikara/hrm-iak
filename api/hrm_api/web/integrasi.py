from fastapi import APIRouter, Depends, Form, Request

from . import kueri
from .akses import butuh_menu, cek_csrf
from .tampilan import alihkan, hari_ini, render

router = APIRouter(include_in_schema=False)


@router.get("/integrasi")
def integrasi(request: Request, f: str = "semua", q: str = "", p=Depends(butuh_menu("integrasi"))):
    f = f if f in kueri.SARINGAN else "semua"
    return render(request, "integrasi.html", aktif="integrasi", saring=f, cari=q,
                  events=kueri.daftar_event(f, q), jumlah=kueri.jumlah_saringan(),
                  modul=kueri.status_integrasi(hari_ini(request)),
                  gagal=kueri.event_gagal(), kode_galat=kueri.kode_galat)


@router.post("/integrasi/kirim-ulang")
def kirim_ulang(request: Request, csrf: str = Form(""), p=Depends(butuh_menu("integrasi"))):
    cek_csrf(request, csrf)
    n = kueri.kirim_ulang_gagal()
    return alihkan("/integrasi", f"{n} event dijadwalkan kirim ulang" if n else "Tidak ada event yang gagal")
