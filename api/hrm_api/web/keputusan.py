"""Menunggu saya: keputusan Manajer HR.

- Cuti tahap 2 (cuti lebih dari 3 hari yang sudah lolos atasan). Saldo dipotong di sini.
- Persetujuan payroll tahap HR. Trigger database memindahkan status dan menulis payroll.approved untuk Finance.
- Kontrak yang hampir habis hanya ditampilkan; perpanjangan dikerjakan di modul Data Karyawan.
"""
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from . import kueri
from .akses import butuh_menu, cek_csrf
from .tampilan import alihkan, hari_ini, render

router = APIRouter(include_in_schema=False)


@router.get("/keputusan")
def daftar(request: Request, p=Depends(butuh_menu("keputusan"))):
    hari = hari_ini(request)
    return render(request, "keputusan.html", aktif="keputusan", hari=hari,
                  payroll=kueri.payroll_menunggu(),
                  cuti=kueri.konteks_antrean(kueri.antrean_tahap2(p.karyawan_id)),
                  kontrak=kueri.kontrak_berakhir(hari), riwayat=kueri.riwayat_manajer(p.karyawan_id))


@router.post("/keputusan/{jenis}/{nomor}")
def putuskan(request: Request, jenis: str, nomor: int, keputusan: str = Form(""), catatan: str = Form(""),
             csrf: str = Form(""), p=Depends(butuh_menu("keputusan"))):
    cek_csrf(request, csrf)
    if jenis not in ("cuti", "payroll") or keputusan not in ("setuju", "tolak"):
        raise HTTPException(404)
    fungsi = kueri.putuskan_cuti_tahap2 if jenis == "cuti" else kueri.putuskan_payroll
    try:
        pesan = fungsi(p.karyawan_id, nomor, keputusan == "setuju", catatan[:500])
    except kueri.GagalPutus as e:
        return alihkan("/keputusan", str(e))
    return alihkan("/keputusan", pesan)
