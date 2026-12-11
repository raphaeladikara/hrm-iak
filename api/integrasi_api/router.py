"""API HRM untuk kelompok lain. Hanya Finance yang memakai: menarik rincian pembayaran gaji.

Autentikasi: Authorization: Bearer <API key HRM> (dibuat Admin sistem di halaman Koneksi modul).
"""
from fastapi import APIRouter, Depends

from core import db
from core.errors import ApiError, GagalPutus
from core.keamanan import butuh_api_key
from modules.payroll.finance import rincian_pembayaran

router = APIRouter(prefix="/api/v1")


@router.get("/health", tags=["Lainnya"])
def health():
    db.satu("select 1")
    return {"status": "ok", "module": "hrm", "database": "ok"}


@router.get("/payroll/{kode}", tags=["Payroll"], dependencies=[Depends(butuh_api_key)])
def rincian_payroll(kode: str):
    """Rincian pembayaran gaji per karyawan (rekening, gaji bersih, beban perusahaan) untuk Finance.
    Isinya sama dengan yang HRM kirim ke POST /api/v1/payroll-requests milik Finance."""
    try:
        return rincian_pembayaran(kode)
    except GagalPutus as e:
        raise ApiError(404 if "tidak ditemukan" in str(e) else 409, "PAYROLL_NOT_READY", str(e))
