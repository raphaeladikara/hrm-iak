"""API key per kelompok untuk endpoint /api/v1. Setiap panggilan yang lolos dicatat sebagai tanda tersambung."""
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core import mitra
from core.errors import ApiError

bearer = HTTPBearer(auto_error=False)


def kenali_pemanggil(request: Request, kred: HTTPAuthorizationCredentials | None):
    modul = mitra.kenali(kred.credentials) if kred else None
    request.state.mitra = modul  # dibaca middleware log di main.py
    if modul:
        mitra.catat_panggilan(modul, f"{request.method} {request.url.path}")
    return modul


def butuh_mitra(*boleh):
    """Dependency: wajib API key HRM milik salah satu kelompok di `boleh` (kosong = semua kelompok)."""
    def cek(request: Request, kred: HTTPAuthorizationCredentials | None = Depends(bearer)):
        modul = kenali_pemanggil(request, kred)
        if not modul:
            raise ApiError(401, "UNAUTHORIZED", "Header Authorization: Bearer <API key HRM> salah atau tidak ada. "
                                                "Minta API key ke Admin sistem HRM.")
        if boleh and modul not in boleh:
            raise ApiError(403, "FORBIDDEN", f"API key {mitra.NAMA[modul]} tidak boleh membuka data ini")
        return modul
    return cek
