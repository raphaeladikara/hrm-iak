"""Layanan mandiri karyawan: Absensi saya, Jadwal shift, Cuti & lembur."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Form, HTTPException, Request

from . import kueri, kueri_saya as ks
from .akses import butuh_menu, cek_csrf
from .tampilan import alihkan, hari_ini, render

router = APIRouter(include_in_schema=False)


def _jalankan(tujuan, fungsi, *args):
    try:
        return alihkan(tujuan, fungsi(*args))
    except kueri.GagalPutus as e:
        return alihkan(tujuan, str(e))


def _bulan(teks, hari):
    try:
        y, m = map(int, teks.split("-"))
        return date(y, m, 1)
    except (ValueError, AttributeError):
        return hari.replace(day=1)


# ---------- Absensi saya ----------

@router.get("/absensi-saya")
def absensi(request: Request, bulan: str = "", u=Depends(butuh_menu("absen"))):
    hari = hari_ini(request)
    awal = _bulan(bulan, hari)
    akhir = min((awal + timedelta(days=32)).replace(day=1) - timedelta(days=1), hari)
    return render(request, "saya/absensi.html", aktif="absen", hari=hari, awal=awal,
                  riwayat=ks.riwayat_absen(u.karyawan_id, awal, akhir) if akhir >= awal else [],
                  rekap=ks.rekap_absen(u.karyawan_id, awal, akhir), jadwal=ks.jadwal_hari(u.karyawan_id, hari),
                  hari_ini_absen=next(iter(ks.riwayat_absen(u.karyawan_id, hari, hari)), None),
                  koreksi=ks.koreksi_saya(u.karyawan_id), jenis_koreksi=ks.JENIS_KOREKSI,
                  sebelum=(awal - timedelta(days=1)).replace(day=1), sesudah=(awal + timedelta(days=32)).replace(day=1))


@router.post("/absensi-saya/masuk")
def masuk(request: Request, csrf: str = Form(""), u=Depends(butuh_menu("absen"))):
    cek_csrf(request, csrf)
    return _jalankan("/absensi-saya", ks.absen_masuk, u.karyawan_id, hari_ini(request))


@router.post("/absensi-saya/pulang")
def pulang(request: Request, csrf: str = Form(""), u=Depends(butuh_menu("absen"))):
    cek_csrf(request, csrf)
    return _jalankan("/absensi-saya", ks.absen_pulang, u.karyawan_id, hari_ini(request))


@router.post("/absensi-saya/koreksi")
def koreksi(request: Request, tanggal: date = Form(...), jenis: str = Form(""), jam_masuk: str = Form(""),
            jam_pulang: str = Form(""), alasan: str = Form(""), csrf: str = Form(""), u=Depends(butuh_menu("absen"))):
    cek_csrf(request, csrf)
    return _jalankan("/absensi-saya", ks.ajukan_koreksi, u.karyawan_id, tanggal, jenis, jam_masuk or None,
                     jam_pulang or None, alasan, hari_ini(request))


# ---------- Jadwal shift ----------

@router.get("/jadwal-saya")
def jadwal(request: Request, geser: int = 0, u=Depends(butuh_menu("jadwal"))):
    hari = hari_ini(request)
    geser = max(-8, min(geser, 8))
    senin = hari - timedelta(days=hari.weekday()) + timedelta(weeks=geser)
    hari14 = ks.jadwal_rentang(u.karyawan_id, senin, senin + timedelta(days=13))
    return render(request, "saya/jadwal.html", aktif="jadwal", hari=hari, geser=geser, senin=senin,
                  minggu=[hari14[:7], hari14[7:]],
                  jumlah_pagi=sum(1 for d in hari14 if d["status_jadwal"] == "TERJADWAL" and d["jam_mulai"].hour < 12))


# ---------- Cuti & lembur ----------

@router.get("/cuti-saya")
def cuti(request: Request, u=Depends(butuh_menu("cuti_saya"))):
    hari = hari_ini(request)
    return render(request, "saya/cuti.html", aktif="cuti_saya", hari=hari, jenis=ks.jenis_cuti(),
                  saldo=ks.saldo_saya(u.karyawan_id, hari.year), pengajuan=ks.pengajuan_saya(u.karyawan_id),
                  rantai=kueri.db.semua("select * from hrm.fn_rantai_penyetuju(%s, 'CUTI', 1)", (u.karyawan_id,)))


@router.post("/cuti-saya/cuti")
def ajukan_cuti(request: Request, jenis: str = Form(""), mulai: date = Form(...), akhir: date = Form(...),
                alasan: str = Form(""), csrf: str = Form(""), u=Depends(butuh_menu("cuti_saya"))):
    cek_csrf(request, csrf)
    return _jalankan("/cuti-saya", ks.ajukan_cuti, u.karyawan_id, jenis, mulai, akhir, alasan, hari_ini(request))


@router.post("/cuti-saya/lembur")
def ajukan_lembur(request: Request, tanggal: date = Form(...), jam_mulai: str = Form(...), jam_selesai: str = Form(...),
                  alasan: str = Form(""), darurat: str = Form(""), tiket: str = Form(""), csrf: str = Form(""),
                  u=Depends(butuh_menu("cuti_saya"))):
    cek_csrf(request, csrf)
    try:
        return _jalankan("/cuti-saya", ks.ajukan_lembur, u.karyawan_id, tanggal, jam_mulai, jam_selesai, alasan,
                         darurat == "1", tiket, hari_ini(request))
    except ValueError:
        return alihkan("/cuti-saya", "Format jam tidak dikenali.")


@router.post("/cuti-saya/{jenis}/{nomor}/batal")
def batal(request: Request, jenis: str, nomor: int, csrf: str = Form(""), u=Depends(butuh_menu("cuti_saya"))):
    cek_csrf(request, csrf)
    if jenis not in ("cuti", "lembur"):
        raise HTTPException(404)
    return _jalankan("/cuti-saya", ks.batalkan, u.karyawan_id, jenis, nomor)
