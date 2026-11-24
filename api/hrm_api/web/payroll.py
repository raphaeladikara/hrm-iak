"""Modul Payroll: Periode payroll, Komponen gaji, Slip semua karyawan, dan Slip gaji milik karyawan sendiri."""
from datetime import date

import requests
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from .. import payroll_hitung
from ..errors import ApiError
from ..payroll_finance import tarik_komponen_finance
from . import kueri, kueri_payroll as kp
from .akses import butuh_menu, cek_csrf
from .tampilan import alihkan, hari_ini, render

router = APIRouter(include_in_schema=False)


def _staf_payroll(p):
    if "STAF_PAYROLL" not in p.peran:
        raise HTTPException(403)


@router.get("/payroll")
def periode(request: Request, p: str = "", u=Depends(butuh_menu("payroll"))):
    daftar = kp.daftar_periode()
    kode = p or next((x["kode_periode"] for x in daftar if x["status_periode"] not in ("PAID", "LOCKED")),
                     daftar[0]["kode_periode"] if daftar else "")
    hari = hari_ini(request)
    return render(request, "payroll/periode.html", aktif="payroll", hari=hari, daftar=daftar,
                  pilih=kp.detail_periode(kode) if kode else None, usul=payroll_hitung.periode_berikut(hari),
                  boleh_ubah="STAF_PAYROLL" in u.peran)


@router.post("/payroll/baru")
def baru(request: Request, kode: str = Form(""), mulai: date = Form(...), akhir: date = Form(...),
         bayar: date = Form(...), csrf: str = Form(""), u=Depends(butuh_menu("payroll"))):
    cek_csrf(request, csrf)
    _staf_payroll(u)
    kode = kode.strip().upper()
    if not kode.startswith("PAY-") or len(kode) != 11:
        return alihkan("/payroll", "Kode periode harus berbentuk PAY-TTTT-BB, contoh PAY-2026-12.")
    try:
        kp.buat_periode(kode, mulai, akhir, bayar, u.karyawan_id)
    except kueri.GagalPutus as e:
        return alihkan("/payroll", str(e))
    return alihkan(f"/payroll?p={kode}", f"Periode {kode} dibuat. Tarik komponen Finance, lalu hitung.")


@router.post("/payroll/{periode_id}/hitung")
def hitung(request: Request, periode_id: int, csrf: str = Form(""), u=Depends(butuh_menu("payroll"))):
    cek_csrf(request, csrf)
    _staf_payroll(u)
    per = kp.kode_periode(periode_id)
    try:
        hasil = payroll_hitung.hitung_periode(periode_id, u.karyawan_id)
    except ValueError as e:
        return alihkan(f"/payroll?p={per['kode_periode']}", str(e))
    return alihkan(f"/payroll?p={per['kode_periode']}",
                   f"{len(hasil)} karyawan dihitung. Periode menunggu persetujuan Manajer HR.")


@router.post("/payroll/{periode_id}/tarik-finance")
def tarik(request: Request, periode_id: int, csrf: str = Form(""), u=Depends(butuh_menu("payroll"))):
    cek_csrf(request, csrf)
    _staf_payroll(u)
    per = kp.kode_periode(periode_id)
    tujuan = f"/payroll?p={per['kode_periode']}"
    try:
        r = tarik_komponen_finance(request.app.state.cfg, per["kode_periode"])
    except (ApiError, RuntimeError, requests.RequestException) as e:
        pesan = e.message if isinstance(e, ApiError) else (str(e) if isinstance(e, RuntimeError) else e.__class__.__name__)
        return alihkan(tujuan, f"Gagal menarik dari Finance: {pesan}")
    return alihkan(tujuan, f"Dari Finance: {r['komisi']} komisi dan {r['pinjaman']} cicilan pinjaman ditarik.")


@router.post("/payroll/{periode_id}/kunci")
def kunci(request: Request, periode_id: int, csrf: str = Form(""), u=Depends(butuh_menu("payroll"))):
    cek_csrf(request, csrf)
    _staf_payroll(u)
    try:
        kode = kp.kunci_periode(periode_id)
    except kueri.GagalPutus as e:
        return alihkan("/payroll", str(e))
    return alihkan(f"/payroll?p={kode}", f"Periode {kode} dikunci.")


@router.get("/komponen-gaji")
def komponen(request: Request, u=Depends(butuh_menu("komponen"))):
    return render(request, "payroll/komponen.html", aktif="komponen", komponen=kp.daftar_komponen(),
                  aturan=payroll_hitung)


@router.get("/slip")
def slip_semua(request: Request, p: str = "", u=Depends(butuh_menu("slip_semua"))):
    daftar = kp.daftar_periode()
    kode = p or (daftar[0]["kode_periode"] if daftar else None)
    return render(request, "payroll/slip_semua.html", aktif="slip_semua", daftar=daftar, kode=kode,
                  slip=kp.daftar_slip(kode=kode) if kode else [])


@router.get("/slip/{pk_id}")
def slip_lihat(request: Request, pk_id: int, u=Depends(butuh_menu("slip_semua"))):
    d = kp.detail_slip(pk_id)
    if not d:
        raise HTTPException(404)
    return render(request, "payroll/slip_detail.html", aktif="slip_semua", kembali="/slip?p=" + d["k"]["kode_periode"],
                  judul="Slip " + d["k"]["nama"], kepala=d["k"], baris=d["baris"])


@router.get("/slip-saya")
def slip_saya(request: Request, u=Depends(butuh_menu("slip"))):
    daftar = kp.daftar_slip(karyawan_id=u.karyawan_id)
    d = kp.detail_slip(daftar[0]["payroll_karyawan_id"]) if daftar else None
    return render(request, "payroll/slip_saya.html", aktif="slip", daftar=daftar, d=d)


@router.get("/slip-saya/{pk_id}")
def slip_saya_lihat(request: Request, pk_id: int, u=Depends(butuh_menu("slip"))):
    daftar = kp.daftar_slip(karyawan_id=u.karyawan_id)
    if pk_id not in [x["payroll_karyawan_id"] for x in daftar]:
        raise HTTPException(404)  # slip orang lain atau belum terbit
    return render(request, "payroll/slip_saya.html", aktif="slip", daftar=daftar, d=kp.detail_slip(pk_id))
