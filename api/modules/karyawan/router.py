"""Halaman Karyawan untuk Staf HR."""
from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request

from core.errors import GagalPutus
from modules.beranda import services as beranda_services
from web.akses import butuh_menu, cek_csrf
from web.tampilan import alihkan, hari_ini, render

from . import services
from .schemas import STATUS_KERJA

router = APIRouter(include_in_schema=False)


@router.get("/karyawan")
def daftar(request: Request, q: str = "", status: str = "", dep: str = "", p=Depends(butuh_menu("karyawan"))):
    status = status if status in STATUS_KERJA else ""
    hari = hari_ini(request)
    ringkas = services.ringkasan_karyawan(hari)
    dep = dep if dep in ringkas["departemen"] else ""
    return render(request, "karyawan.html", aktif="karyawan", cari=q, status_pilih=status, dep_pilih=dep,
                  daftar=services.daftar_karyawan(q, status, dep), ringkas=ringkas, hadir=beranda_services.kehadiran(hari),
                  status_kerja=STATUS_KERJA)


@router.get("/karyawan/{karyawan_id}")
def detail(request: Request, karyawan_id: str, p=Depends(butuh_menu("karyawan"))):
    hari = hari_ini(request)
    d = services.profil(karyawan_id, hari)
    if not d:
        raise HTTPException(404)
    d["kar"] = d.pop("k")  # "k" sudah dipakai dasar.html untuk makro
    return render(request, "karyawan_detail.html", aktif="karyawan", hari=hari, judul=d["kar"]["nama_lengkap"],
                  **d, **services.pilihan_form())


def _jalankan(karyawan_id, fungsi, *args):
    try:
        return alihkan(f"/karyawan/{karyawan_id}", fungsi(*args))
    except GagalPutus as e:
        return alihkan(f"/karyawan/{karyawan_id}", str(e))


@router.post("/karyawan/{karyawan_id}/ubah")
def ubah(request: Request, karyawan_id: str, jabatan_id: int = Form(...), area_id: str = Form(""), atasan_id: str = Form(""),
         gaji: int = Form(...), ptkp: str = Form(""), bank: str = Form(""), rekening: str = Form(""), email: str = Form(""),
         csrf: str = Form(""), p=Depends(butuh_menu("karyawan"))):
    cek_csrf(request, csrf)
    return _jalankan(karyawan_id, services.ubah_karyawan, karyawan_id, jabatan_id, int(area_id) if area_id else None,
                     atasan_id, gaji, ptkp, bank, rekening, email)


@router.post("/karyawan/{karyawan_id}/kontrak")
def kontrak(request: Request, karyawan_id: str, jenis: str = Form(""), mulai: date = Form(...), akhir: str = Form(""),
            csrf: str = Form(""), p=Depends(butuh_menu("karyawan"))):
    cek_csrf(request, csrf)
    return _jalankan(karyawan_id, services.tambah_kontrak, karyawan_id, jenis, mulai,
                     date.fromisoformat(akhir) if akhir else None, p.karyawan_id)


@router.post("/karyawan/{karyawan_id}/offboarding")
def offboarding(request: Request, karyawan_id: str, jenis: str = Form(""), efektif: date = Form(...),
                alasan: str = Form(""), csrf: str = Form(""), p=Depends(butuh_menu("karyawan"))):
    cek_csrf(request, csrf)
    if karyawan_id == p.karyawan_id:
        return alihkan(f"/karyawan/{karyawan_id}", "Offboarding diri sendiri harus dicatat Staf HR lain.")
    return _jalankan(karyawan_id, services.ajukan_offboarding, karyawan_id, jenis, efektif, alasan, hari_ini(request))


@router.post("/karyawan/{karyawan_id}/offboarding/{aksi}")
def offboarding_aksi(request: Request, karyawan_id: str, aksi: str, csrf: str = Form(""), p=Depends(butuh_menu("karyawan"))):
    cek_csrf(request, csrf)
    if aksi == "selesai":
        return _jalankan(karyawan_id, services.selesai_offboarding, karyawan_id, hari_ini(request))
    if aksi == "batal":
        return _jalankan(karyawan_id, services.batal_offboarding, karyawan_id)
    raise HTTPException(404)
