"""Persetujuan tahap 1 untuk atasan: cuti, izin, sakit, dan lembur dari tim.

Siapa penyetujunya ditentukan hrm.fn_rantai_penyetuju (matriks approval + delegasi), bukan kolom atasan_id
saja, jadi delegasi yang aktif juga berlaku. Cuti lebih dari 3 hari diteruskan ke Manajer HR (tahap 2).
"""
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from . import kueri
from .akses import butuh_menu, cek_csrf
from .tampilan import alihkan, hari_ini, render

router = APIRouter(include_in_schema=False)
SARINGAN = {"semua": "Semua", "cuti": "Cuti & izin", "lembur": "Lembur"}


@router.get("/persetujuan")
def daftar(request: Request, f: str = "semua", p=Depends(butuh_menu("persetujuan"))):
    f = f if f in SARINGAN else "semua"
    semua = kueri.antrean_persetujuan(p.karyawan_id)
    antrean = [a for a in semua if f == "semua" or a["jenis"] == f]
    hari = hari_ini(request)
    return render(request, "persetujuan.html", aktif="persetujuan", hari=hari, saring=f, saringan=SARINGAN,
                  antrean=kueri.konteks_antrean(antrean), jumlah={
                      "semua": len(semua), "cuti": sum(1 for a in semua if a["jenis"] == "cuti"),
                      "lembur": sum(1 for a in semua if a["jenis"] == "lembur")},
                  riwayat=kueri.riwayat_keputusan(p.karyawan_id),
                  ringkas=kueri.ringkasan_keputusan(p.karyawan_id, hari))


@router.post("/persetujuan/{jenis}/{nomor}")
def putuskan(request: Request, jenis: str, nomor: int, keputusan: str = Form(""), catatan: str = Form(""),
             kembali: str = Form("/persetujuan"), csrf: str = Form(""), p=Depends(butuh_menu("persetujuan"))):
    cek_csrf(request, csrf)
    if jenis not in ("cuti", "lembur") or keputusan not in ("setuju", "tolak"):
        raise HTTPException(404)
    kembali = kembali if kembali in ("/", "/persetujuan") else "/persetujuan"
    fungsi = kueri.putuskan_cuti if jenis == "cuti" else kueri.putuskan_lembur
    try:
        pesan = fungsi(p.karyawan_id, nomor, keputusan == "setuju", catatan[:500])
    except kueri.GagalPutus as e:
        return alihkan(kembali, str(e))
    return alihkan(kembali, pesan)
