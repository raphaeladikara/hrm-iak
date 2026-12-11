"""API HRM untuk Finance, CRM, dan SCM.

Autentikasi: Authorization: Bearer <API key HRM untuk kelompok itu>. Key dibuat Admin sistem HRM di halaman
Koneksi modul, satu per kelompok. Gaji dan rekening hanya ada di /payroll dan hanya untuk key Finance.
"""
from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials

from core import db
from core.errors import ApiError, GagalPutus
from core.keamanan import bearer, butuh_mitra, kenali_pemanggil
from modules.payroll.finance import rincian_pembayaran

router = APIRouter(prefix="/api/v1")

KOLOM_KARYAWAN = """
    select k.karyawan_id as employee_id, k.nama_lengkap as name, j.nama_jabatan as position,
           j.kode as position_code, j.kelompok_kerja as work_group,
           d.kode as department_code, d.nama_departemen as department, d.kode_pusat_biaya as cost_center,
           a.kode as area_code, a.nama_area as area_name, a.kota as city,
           k.email_kantor as email, k.no_telepon as phone, k.status_kerja as status,
           k.atasan_id as manager_id, k.tgl_masuk as join_date
      from hrm.karyawan k
      join hrm.jabatan j on j.jabatan_id = k.jabatan_id
      join hrm.departemen d on d.departemen_id = j.departemen_id
      left join hrm.area_kerja a on a.area_id = k.area_id
"""
AKTIF = ("ONBOARDING", "PROBATION", "AKTIF")


@router.get("/health", tags=["Koneksi"])
def health(request: Request, kred: HTTPAuthorizationCredentials | None = Depends(bearer)):
    """Cek server HRM. Kalau dipanggil dengan API key, jawabannya menyebut kelompok pemilik key
    dan halaman Koneksi HRM mencatat kalian sudah tersambung."""
    db.satu("select 1")
    return {"status": "ok", "module": "hrm", "database": "ok", "caller": kenali_pemanggil(request, kred)}


@router.get("/employees", tags=["Karyawan"])
def daftar_karyawan(department: str | None = None, work_group: str | None = None, area: str | None = None,
                    city: str | None = None, status: str = "ACTIVE", q: str | None = None,
                    available_on: date | None = None, modul=Depends(butuh_mitra())):
    """Daftar karyawan tanpa gaji dan rekening.

    - `department`: kode departemen (DEP-06) atau pusat biaya (CC-600)
    - `work_group`: KANTOR, TEKNISI, SUPPORT, GUDANG
    - `area` (kode area) dan `city` (nama kota)
    - `status`: ACTIVE (default: onboarding, probation, aktif), ALL, atau satu status HRM
    - `q`: cari nama
    - `available_on`: YYYY-MM-DD, buang karyawan yang cutinya disetujui pada tanggal itu
    """
    syarat, nilai = [], []
    if department:
        syarat.append("(d.kode = %s or d.kode_pusat_biaya = %s)")
        nilai += [department, department]
    if work_group:
        syarat.append("j.kelompok_kerja = %s")
        nilai.append(work_group.upper())
    if area:
        syarat.append("a.kode = %s")
        nilai.append(area)
    if city:
        syarat.append("a.kota ilike %s")
        nilai.append(city)
    if status.upper() == "ACTIVE":
        syarat.append("k.status_kerja = any(%s)")
        nilai.append(list(AKTIF))
    elif status.upper() != "ALL":
        syarat.append("k.status_kerja = %s")
        nilai.append(status.upper())
    if q:
        syarat.append("k.nama_lengkap ilike %s")
        nilai.append(f"%{q}%")
    if available_on:
        syarat.append("""not exists (select 1 from hrm.cuti c where c.karyawan_id = k.karyawan_id
                           and c.status_pengajuan = 'DISETUJUI' and %s between c.tgl_mulai and c.tgl_akhir)""")
        nilai.append(available_on)
    where = (" where " + " and ".join(syarat)) if syarat else ""
    data = db.semua(KOLOM_KARYAWAN + where + " order by k.karyawan_id", nilai)
    return {"total": len(data), "data": data}


@router.get("/employees/{employee_id}", tags=["Karyawan"])
def detail_karyawan(employee_id: str, modul=Depends(butuh_mitra())):
    row = db.satu(KOLOM_KARYAWAN + " where k.karyawan_id = %s", (employee_id,))
    if not row:
        raise ApiError(404, "EMPLOYEE_NOT_FOUND", f"Karyawan {employee_id} tidak ditemukan")
    return row


@router.get("/departments", tags=["Karyawan"])
def daftar_departemen(modul=Depends(butuh_mitra())):
    rows = db.semua("""select kode as department_code, nama_departemen as department, kode_pusat_biaya as cost_center,
                              jumlah_karyawan_aktif as active_employees
                         from hrm.v_departemen order by kode""")
    return {"total": len(rows), "data": rows}


@router.get("/payroll/{kode}", tags=["Payroll"])
def rincian_payroll(kode: str, modul=Depends(butuh_mitra("FINANCE"))):
    """Khusus Finance. Rincian pembayaran gaji per karyawan (rekening, gaji bersih, beban perusahaan).
    Isinya sama dengan yang HRM kirim ke POST /api/v1/payroll-requests milik Finance."""
    try:
        return rincian_pembayaran(kode)
    except GagalPutus as e:
        raise ApiError(404 if "tidak ditemukan" in str(e) else 409, "PAYROLL_NOT_READY", str(e))
