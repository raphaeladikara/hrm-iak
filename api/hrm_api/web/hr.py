"""Halaman atasan dan Staf HR: Kehadiran tim, Absensi & shift, Pengajuan cuti & lembur, Kinerja & sertifikat, Rekrutmen."""
from datetime import date, timedelta

import requests
from fastapi import APIRouter, Depends, Form, HTTPException, Request

from ..errors import ApiError
from ..klien_modul import ambil_kpi, cek_anggaran
from . import kueri, kueri_hr as kh, kueri_saya as ks
from .akses import butuh_menu, cek_csrf
from .tampilan import alihkan, hari_ini, render

router = APIRouter(include_in_schema=False)


def _jalankan(tujuan, fungsi, *args):
    try:
        return alihkan(tujuan, fungsi(*args))
    except kueri.GagalPutus as e:
        return alihkan(tujuan, str(e))


# ---------- Kehadiran tim ----------

@router.get("/tim")
def tim(request: Request, bulan: str = "", u=Depends(butuh_menu("tim"))):
    hari = hari_ini(request)
    try:
        y, m = map(int, bulan.split("-"))
        awal = date(y, m, 1)
    except ValueError:
        awal = hari.replace(day=1)
    akhir = (awal + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return render(request, "hr/tim.html", aktif="tim", hari=hari, awal=awal, akhir=akhir,
                  tim=kh.rekap_tim(u.karyawan_id, awal, akhir, hari),
                  sebelum=(awal - timedelta(days=1)).replace(day=1), sesudah=akhir + timedelta(days=1))


# ---------- Absensi & shift ----------

@router.get("/absensi")
def absensi(request: Request, geser: int = 0, kelompok: str = "", u=Depends(butuh_menu("absensi"))):
    hari = hari_ini(request)
    senin = hari - timedelta(days=hari.weekday()) + timedelta(weeks=max(-8, min(geser, 8)))
    kelompok = kelompok if kelompok in ("TEKNISI", "SUPPORT", "GUDANG", "KANTOR") else ""
    orang, hari7, grid = kh.jadwal_semua(senin, 7, kelompok or None)
    ada_shift = {kid for kid, sel in grid.items() if any(b["jenis"] == "shift" for c in sel for b in c)}
    return render(request, "hr/absensi.html", aktif="absensi", hari=hari, geser=geser, kelompok=kelompok,
                  jumlah_shift=sum(1 for sel in grid.values() for c in sel for b in c if b["jenis"] == "shift"),
                  belum_jadwal=sum(1 for o in orang if o["kelompok_kerja"] != "KANTOR" and o["karyawan_id"] not in ada_shift),
                  orang=orang, hari7=hari7, grid=grid, shift=kh.daftar_shift(), koreksi=kh.antrean_koreksi(),
                  rekap=kh.rekap_hari(hari), jenis_koreksi=ks.JENIS_KOREKSI, semua=kh.karyawan_aktif())


@router.post("/absensi/jadwal")
async def atur_jadwal(request: Request, u=Depends(butuh_menu("absensi"))):
    form = await request.form()
    cek_csrf(request, form.get("csrf"))
    try:
        mulai, akhir = date.fromisoformat(form.get("mulai", "")), date.fromisoformat(form.get("akhir", ""))
    except ValueError:
        return alihkan("/absensi", "Isi tanggal mulai dan akhir.")
    return _jalankan("/absensi", kh.atur_shift, form.getlist("karyawan"), mulai, akhir, form.get("shift", ""),
                     form.get("lokasi", ""), form.get("lewati") == "1", hari_ini(request))


@router.post("/absensi/koreksi/{koreksi_id}")
def koreksi(request: Request, koreksi_id: int, keputusan: str = Form(""), csrf: str = Form(""),
            u=Depends(butuh_menu("absensi"))):
    cek_csrf(request, csrf)
    return _jalankan("/absensi", kh.putuskan_koreksi, u.karyawan_id, koreksi_id, keputusan == "setuju")


# ---------- Pengajuan cuti & lembur ----------

@router.get("/cuti")
def cuti(request: Request, f: str = "menunggu", q: str = "", tahun: int = 0, u=Depends(butuh_menu("cuti"))):
    hari = hari_ini(request)
    f = f if f in ("menunggu", "disetujui", "ditolak", "semua") else "menunggu"
    tahun = tahun or hari.year
    return render(request, "hr/cuti.html", aktif="cuti", hari=hari, saring=f, cari=q, tahun=tahun,
                  pengajuan=kh.semua_pengajuan(f, q), jumlah=kh.jumlah_pengajuan(), saldo=kh.saldo_semua(tahun))


@router.post("/cuti/saldo")
def saldo(request: Request, karyawan_id: str = Form(""), tahun: int = Form(...), hak: float = Form(...),
          csrf: str = Form(""), u=Depends(butuh_menu("cuti"))):
    cek_csrf(request, csrf)
    return _jalankan(f"/cuti?tahun={tahun}", kh.atur_saldo, karyawan_id, tahun, hak)


@router.post("/cuti/saldo-awal")
def saldo_awal(request: Request, tahun: int = Form(...), csrf: str = Form(""), u=Depends(butuh_menu("cuti"))):
    cek_csrf(request, csrf)
    return _jalankan(f"/cuti?tahun={tahun}", kh.isi_saldo_awal, tahun)


# ---------- Kinerja, sertifikat, disiplin ----------

@router.get("/kinerja")
def kinerja(request: Request, tahun: int = 0, kuartal: int = 0, tab: str = "kinerja", u=Depends(butuh_menu("kinerja"))):
    hari = hari_ini(request)
    tahun = tahun or hari.year
    kuartal = kuartal if 1 <= kuartal <= 4 else (hari.month - 1) // 3 + 1
    return render(request, "hr/kinerja.html", aktif="kinerja", hari=hari, tahun=tahun, kuartal=kuartal,
                  bagian=tab if tab in ("kinerja", "sertifikat", "disiplin") else "kinerja",
                  penilaian=kh.penilaian(tahun, kuartal), sertifikat=kh.sertifikat_semua(hari),
                  disiplin=kh.disiplin_semua(), semua=kh.karyawan_aktif())


@router.post("/kinerja/penilaian")
def penilaian(request: Request, karyawan_id: str = Form(""), tahun: int = Form(...), kuartal: int = Form(...),
              kpi: str = Form(""), perilaku: float = Form(...), kehadiran: str = Form(""), sumber: str = Form("INTERNAL"),
              referensi: str = Form(""), csrf: str = Form(""), u=Depends(butuh_menu("kinerja"))):
    cek_csrf(request, csrf)
    tujuan = f"/kinerja?tahun={tahun}&kuartal={kuartal}"
    try:
        if sumber == "CRM" and not kpi:
            r = ambil_kpi(request.app.state.cfg, karyawan_id, f"{tahun}-Q{kuartal}")
            kpi = r.get("score") if isinstance(r, dict) else None
            referensi = referensi or (r.get("kpi_id") if isinstance(r, dict) else "")
            if kpi is None:
                return alihkan(tujuan, "CRM tidak mengirim nilai KPI untuk karyawan dan kuartal ini.")
        nilai_hadir = float(kehadiran) if kehadiran else kh.kehadiran_kuartal(karyawan_id, tahun, kuartal)
        if nilai_hadir is None:
            return alihkan(tujuan, "Belum ada jadwal di kuartal itu, isi nilai kehadiran secara manual.")
        return _jalankan(tujuan, kh.simpan_penilaian, u.karyawan_id, karyawan_id, tahun, kuartal, float(kpi),
                         perilaku, nilai_hadir, sumber, referensi)
    except (ApiError, RuntimeError, requests.RequestException) as e:
        return alihkan(tujuan, f"Gagal mengambil KPI dari CRM: {getattr(e, 'message', e.__class__.__name__)}")
    except ValueError:
        return alihkan(tujuan, "Nilai KPI dan kehadiran harus angka.")


@router.post("/kinerja/sertifikat")
def sertifikat(request: Request, karyawan_id: str = Form(""), jenis: str = Form(""), nama: str = Form(""),
               nomor: str = Form(""), terbit: date = Form(...), kedaluwarsa: str = Form(""), csrf: str = Form(""),
               u=Depends(butuh_menu("kinerja"))):
    cek_csrf(request, csrf)
    return _jalankan("/kinerja?tab=sertifikat", kh.simpan_sertifikat, karyawan_id, jenis, nama, nomor, terbit,
                     date.fromisoformat(kedaluwarsa) if kedaluwarsa else None)


@router.post("/kinerja/sertifikat/{sid}/cabut")
def cabut(request: Request, sid: int, csrf: str = Form(""), u=Depends(butuh_menu("kinerja"))):
    cek_csrf(request, csrf)
    return _jalankan("/kinerja?tab=sertifikat", kh.cabut_sertifikat, sid)


@router.post("/kinerja/disiplin")
def disiplin(request: Request, karyawan_id: str = Form(""), jenis: str = Form(""), alasan: str = Form(""),
             mulai: date = Form(...), akhir: str = Form(""), csrf: str = Form(""), u=Depends(butuh_menu("kinerja"))):
    cek_csrf(request, csrf)
    return _jalankan("/kinerja?tab=disiplin", kh.simpan_disiplin, u.karyawan_id, karyawan_id, jenis, alasan, mulai,
                     date.fromisoformat(akhir) if akhir else None)


@router.post("/kinerja/disiplin/{did}/{status}")
def disiplin_status(request: Request, did: int, status: str, csrf: str = Form(""), u=Depends(butuh_menu("kinerja"))):
    cek_csrf(request, csrf)
    return _jalankan("/kinerja?tab=disiplin", kh.ubah_disiplin, did, status.upper())


# ---------- Rekrutmen dan onboarding ----------

@router.get("/rekrutmen")
def rekrutmen(request: Request, u=Depends(butuh_menu("rekrut"))):
    hari = hari_ini(request)
    pelamar = kh.daftar_pelamar()
    return render(request, "hr/rekrutmen.html", aktif="rekrut", hari=hari, pelamar=pelamar,
                  seleksi={p["pelamar_id"]: kh.seleksi_pelamar(p["pelamar_id"]) for p in pelamar
                           if p["status_lamaran"] in ("SELEKSI", "DITAWARI", "BARU")},
                  onboarding=kh.daftar_onboarding(), tahap=kh.TAHAP_SELEKSI, **kh.pilihan_form())


@router.post("/rekrutmen/pelamar")
def pelamar(request: Request, jabatan_id: int = Form(...), nama: str = Form(""), email: str = Form(""),
            telepon: str = Form(""), csrf: str = Form(""), u=Depends(butuh_menu("rekrut"))):
    cek_csrf(request, csrf)
    return _jalankan("/rekrutmen", kh.tambah_pelamar, jabatan_id, nama, email, telepon, hari_ini(request))


@router.post("/rekrutmen/{pid}/seleksi")
def seleksi(request: Request, pid: int, tahap: str = Form(""), hasil: str = Form(""), catatan: str = Form(""),
            csrf: str = Form(""), u=Depends(butuh_menu("rekrut"))):
    cek_csrf(request, csrf)
    return _jalankan("/rekrutmen", kh.catat_seleksi, pid, tahap, hasil, catatan, hari_ini(request))


@router.post("/rekrutmen/{pid}/mundur")
def pelamar_mundur(request: Request, pid: int, csrf: str = Form(""), u=Depends(butuh_menu("rekrut"))):
    cek_csrf(request, csrf)
    return _jalankan("/rekrutmen", kh.mundur, pid)


@router.post("/rekrutmen/{pid}/terima")
def terima(request: Request, pid: int, tgl_masuk: date = Form(...), gaji: int = Form(...), area_id: int = Form(...),
           atasan_id: str = Form(""), ptkp: str = Form("TK/0"), csrf: str = Form(""), u=Depends(butuh_menu("rekrut"))):
    cek_csrf(request, csrf)
    p = next((x for x in kh.daftar_pelamar() if x["pelamar_id"] == pid), None)
    if not p:
        raise HTTPException(404)
    # Rancangan: cek anggaran Finance sebelum menerima karyawan baru. Kalau Finance belum terhubung, dicatat di pesan.
    catatan = ""
    try:
        hasil = cek_anggaran(request.app.state.cfg, p["kode_pusat_biaya"], gaji * 12, f"Rekrutmen {p['jabatan']}")
        if isinstance(hasil, dict) and hasil.get("approved") is False:
            return alihkan("/rekrutmen", f"Finance menolak: anggaran {p['kode_pusat_biaya']} tidak cukup.")
    except RuntimeError:
        catatan = " Cek anggaran dilewati karena alamat API Finance belum diisi."
    except (ApiError, requests.RequestException) as e:
        catatan = f" Cek anggaran ke Finance belum bisa dilakukan ({getattr(e, 'message', e.__class__.__name__)}), mohon konfirmasi manual."
    try:
        kid = kh.terima_pelamar(pid, tgl_masuk, gaji, area_id, atasan_id, ptkp, u.karyawan_id)
    except kueri.GagalPutus as e:
        return alihkan("/rekrutmen", str(e))
    return alihkan(f"/karyawan/{kid}", f"{p['nama_lengkap']} diterima sebagai {kid}. Event employee.hired dikirim.{catatan}")


@router.post("/rekrutmen/onboarding/{kid}/selesai")
def onboarding_selesai(request: Request, kid: str, csrf: str = Form(""), u=Depends(butuh_menu("rekrut"))):
    cek_csrf(request, csrf)
    return _jalankan("/rekrutmen", kh.selesai_onboarding, kid, hari_ini(request))
