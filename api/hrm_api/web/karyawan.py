"""Data karyawan: daftar, profil, ubah data, kontrak, dan offboarding.

Karyawan baru masuk lewat Rekrutmen (pelamar yang lolos penawaran), supaya pelamar_id dan cek anggaran ikut tercatat.
Trigger database menulis event employee.hired, employee.offboarding, dan employee.terminated ke outbox.
"""
from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request

from . import kueri, kueri_hr as kh
from .akses import butuh_menu, cek_csrf
from .tampilan import alihkan, hari_ini, render

router = APIRouter(include_in_schema=False)


@router.get("/karyawan")
def daftar(request: Request, q: str = "", status: str = "", dep: str = "", p=Depends(butuh_menu("karyawan"))):
    status = status if status in kueri.STATUS_KERJA else ""
    hari = hari_ini(request)
    ringkas = kueri.ringkasan_karyawan(hari)
    dep = dep if dep in ringkas["departemen"] else ""
    return render(request, "karyawan.html", aktif="karyawan", cari=q, status_pilih=status, dep_pilih=dep,
                  daftar=kueri.daftar_karyawan(q, status, dep), ringkas=ringkas, hadir=kueri.kehadiran(hari),
                  status_kerja=kueri.STATUS_KERJA)


@router.get("/karyawan/{karyawan_id}")
def detail(request: Request, karyawan_id: str, p=Depends(butuh_menu("karyawan"))):
    hari = hari_ini(request)
    d = kh.profil(karyawan_id, hari)
    if not d:
        raise HTTPException(404)
    d["kar"] = d.pop("k")  # "k" sudah dipakai dasar.html untuk makro
    return render(request, "karyawan_detail.html", aktif="karyawan", hari=hari, judul=d["kar"]["nama_lengkap"],
                  **d, **kh.pilihan_form())


def _jalankan(karyawan_id, fungsi, *args):
    try:
        return alihkan(f"/karyawan/{karyawan_id}", fungsi(*args))
    except kueri.GagalPutus as e:
        return alihkan(f"/karyawan/{karyawan_id}", str(e))


@router.post("/karyawan/{karyawan_id}/ubah")
def ubah(request: Request, karyawan_id: str, jabatan_id: int = Form(...), area_id: str = Form(""), atasan_id: str = Form(""),
         gaji: int = Form(...), ptkp: str = Form(""), bank: str = Form(""), rekening: str = Form(""), email: str = Form(""),
         csrf: str = Form(""), p=Depends(butuh_menu("karyawan"))):
    cek_csrf(request, csrf)
    return _jalankan(karyawan_id, kh.ubah_karyawan, karyawan_id, jabatan_id, int(area_id) if area_id else None,
                     atasan_id, gaji, ptkp, bank, rekening, email)


@router.post("/karyawan/{karyawan_id}/kontrak")
def kontrak(request: Request, karyawan_id: str, jenis: str = Form(""), mulai: date = Form(...), akhir: str = Form(""),
            csrf: str = Form(""), p=Depends(butuh_menu("karyawan"))):
    cek_csrf(request, csrf)
    return _jalankan(karyawan_id, kh.tambah_kontrak, karyawan_id, jenis, mulai,
                     date.fromisoformat(akhir) if akhir else None, p.karyawan_id)


@router.post("/karyawan/{karyawan_id}/offboarding")
def offboarding(request: Request, karyawan_id: str, jenis: str = Form(""), efektif: date = Form(...),
                alasan: str = Form(""), csrf: str = Form(""), p=Depends(butuh_menu("karyawan"))):
    cek_csrf(request, csrf)
    if karyawan_id == p.karyawan_id:
        return alihkan(f"/karyawan/{karyawan_id}", "Offboarding diri sendiri harus dicatat Staf HR lain.")
    return _jalankan(karyawan_id, kh.ajukan_offboarding, karyawan_id, jenis, efektif, alasan, hari_ini(request))


@router.post("/karyawan/{karyawan_id}/offboarding/{aksi}")
def offboarding_aksi(request: Request, karyawan_id: str, aksi: str, csrf: str = Form(""), p=Depends(butuh_menu("karyawan"))):
    cek_csrf(request, csrf)
    if aksi == "selesai":
        return _jalankan(karyawan_id, kh.selesai_offboarding, karyawan_id, hari_ini(request))
    if aksi == "batal":
        return _jalankan(karyawan_id, kh.batal_offboarding, karyawan_id)
    raise HTTPException(404)
