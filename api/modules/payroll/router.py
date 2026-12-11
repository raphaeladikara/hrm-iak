"""Halaman payroll: periode, hitung, kirim ke Finance, invoice, lunas, kunci, komponen, slip."""
from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import JSONResponse

from core.errors import ApiError, GagalPutus
from modules.payroll import hitung as payroll_hitung
from modules.payroll import finance
from web.akses import butuh_menu, cek_csrf
from web.tampilan import alihkan, hari_ini, render

from . import services

router = APIRouter(include_in_schema=False)


def _staf_payroll(p):
    if "STAF_PAYROLL" not in p.peran:
        raise HTTPException(403)


@router.get("/payroll")
def periode(request: Request, p: str = "", u=Depends(butuh_menu("payroll"))):
    daftar = services.daftar_periode()
    kode = p or next((x["kode_periode"] for x in daftar if x["status_periode"] not in ("PAID", "LOCKED")),
                     daftar[0]["kode_periode"] if daftar else "")
    hari = hari_ini(request)
    return render(request, "payroll/periode.html", aktif="payroll", hari=hari, daftar=daftar,
                  pilih=services.detail_periode(kode) if kode else None, usul=payroll_hitung.periode_berikut(hari),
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
        services.buat_periode(kode, mulai, akhir, bayar, u.karyawan_id)
    except GagalPutus as e:
        return alihkan("/payroll", str(e))
    return alihkan(f"/payroll?p={kode}", f"Periode {kode} dibuat. Hitung setelah absensi lengkap.")


@router.post("/payroll/{periode_id}/hitung")
def hitung(request: Request, periode_id: int, csrf: str = Form(""), u=Depends(butuh_menu("payroll"))):
    cek_csrf(request, csrf)
    _staf_payroll(u)
    per = services.kode_periode(periode_id)
    try:
        hasil = payroll_hitung.hitung_periode(periode_id, u.karyawan_id)
    except ValueError as e:
        return alihkan(f"/payroll?p={per['kode_periode']}", str(e))
    return alihkan(f"/payroll?p={per['kode_periode']}",
                   f"{len(hasil)} karyawan dihitung. Periode menunggu persetujuan Manajer HR.")


@router.post("/payroll/{periode_id}/kirim-finance")
def kirim_finance(request: Request, periode_id: int, csrf: str = Form(""), u=Depends(butuh_menu("payroll"))):
    cek_csrf(request, csrf)
    _staf_payroll(u)
    return _jalankan_finance(periode_id, finance.kirim_ke_finance, u.karyawan_id,
                             sukses="Rincian pembayaran terkirim ke Finance. Ambil invoice setelah Finance menerbitkannya.")


@router.post("/payroll/{periode_id}/ambil-invoice")
def ambil_invoice(request: Request, periode_id: int, csrf: str = Form(""), u=Depends(butuh_menu("payroll"))):
    cek_csrf(request, csrf)
    _staf_payroll(u)
    return _jalankan_finance(periode_id, finance.ambil_invoice, sukses="Invoice dari Finance tersimpan.")


@router.post("/payroll/{periode_id}/catat-invoice")
def catat_invoice(request: Request, periode_id: int, no_invoice: str = Form(""), tgl_invoice: str = Form(""),
                  nominal: str = Form(""), csrf: str = Form(""), u=Depends(butuh_menu("payroll"))):
    """Cadangan kalau API Finance tidak bisa dihubungi: nomor invoice diketik dari dokumen Finance."""
    cek_csrf(request, csrf)
    _staf_payroll(u)
    inv = {"invoice_no": no_invoice, "invoice_date": tgl_invoice or None,
           "amount": int(nominal.replace(".", "")) if nominal.replace(".", "").isdigit() else None}
    return _jalankan_finance(periode_id, finance.catat_invoice, inv, u.karyawan_id, sukses="Invoice dicatat.")


@router.get("/payroll/{periode_id}/rincian.json")
def rincian_json(request: Request, periode_id: int, u=Depends(butuh_menu("payroll"))):
    _staf_payroll(u)
    kode = services.kode_periode(periode_id)["kode_periode"]
    try:
        isi = finance.rincian_pembayaran(kode)
    except GagalPutus as e:
        return alihkan(f"/payroll?p={kode}", str(e))
    return JSONResponse(isi, headers={"Content-Disposition": f'attachment; filename="rincian-{kode}.json"'})


@router.post("/payroll/{periode_id}/lunas")
def lunas(request: Request, periode_id: int, csrf: str = Form(""), u=Depends(butuh_menu("payroll"))):
    cek_csrf(request, csrf)
    _staf_payroll(u)
    return _jalankan_finance(periode_id, finance.tandai_lunas, u.karyawan_id,
                             sukses="Payroll ditandai lunas. Slip gaji terbit untuk semua karyawan.")


def _jalankan_finance(periode_id, fungsi, *args, sukses):
    kode = services.kode_periode(periode_id)["kode_periode"]
    tujuan = f"/payroll?p={kode}"
    try:
        peringatan = fungsi(kode, *args)
    except (ApiError, GagalPutus) as e:
        return alihkan(tujuan, getattr(e, "message", None) or str(e))
    return alihkan(tujuan, sukses + (f" {peringatan}" if peringatan else ""))


@router.post("/payroll/{periode_id}/kunci")
def kunci(request: Request, periode_id: int, csrf: str = Form(""), u=Depends(butuh_menu("payroll"))):
    cek_csrf(request, csrf)
    _staf_payroll(u)
    try:
        kode = services.kunci_periode(periode_id)
    except GagalPutus as e:
        return alihkan("/payroll", str(e))
    return alihkan(f"/payroll?p={kode}", f"Periode {kode} dikunci.")


@router.get("/komponen-gaji")
def komponen(request: Request, u=Depends(butuh_menu("komponen"))):
    return render(request, "payroll/komponen.html", aktif="komponen", komponen=services.daftar_komponen(),
                  aturan=payroll_hitung)


@router.get("/slip")
def slip_semua(request: Request, p: str = "", u=Depends(butuh_menu("slip_semua"))):
    daftar = services.daftar_periode()
    kode = p or (daftar[0]["kode_periode"] if daftar else None)
    return render(request, "payroll/slip_semua.html", aktif="slip_semua", daftar=daftar, kode=kode,
                  slip=services.daftar_slip(kode=kode) if kode else [])


@router.get("/slip/{pk_id}")
def slip_lihat(request: Request, pk_id: int, u=Depends(butuh_menu("slip_semua"))):
    d = services.detail_slip(pk_id)
    if not d:
        raise HTTPException(404)
    return render(request, "payroll/slip_detail.html", aktif="slip_semua", kembali="/slip?p=" + d["k"]["kode_periode"],
                  judul="Slip " + d["k"]["nama"], kepala=d["k"], baris=d["baris"])


@router.get("/slip-saya")
def slip_saya(request: Request, u=Depends(butuh_menu("slip"))):
    daftar = services.daftar_slip(karyawan_id=u.karyawan_id)
    d = services.detail_slip(daftar[0]["payroll_karyawan_id"]) if daftar else None
    return render(request, "payroll/slip_saya.html", aktif="slip", daftar=daftar, d=d)


@router.get("/slip-saya/{pk_id}")
def slip_saya_lihat(request: Request, pk_id: int, u=Depends(butuh_menu("slip"))):
    daftar = services.daftar_slip(karyawan_id=u.karyawan_id)
    if pk_id not in [x["payroll_karyawan_id"] for x in daftar]:
        raise HTTPException(404)  # slip orang lain atau belum terbit
    return render(request, "payroll/slip_saya.html", aktif="slip", daftar=daftar, d=services.detail_slip(pk_id))
