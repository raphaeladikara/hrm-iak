"""API key untuk endpoint /api/v1 yang dipanggil Finance dan CRM."""
import hmac

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core import pengaturan
from core.errors import ApiError

bearer = HTTPBearer(auto_error=False)


def butuh_api_key(kred: HTTPAuthorizationCredentials | None = Depends(bearer)):
    kunci = pengaturan.ambil("HRM_API_KEY")
    if not kunci:
        raise ApiError(503, "API_KEY_NOT_SET", "Admin sistem HRM belum membuat API key di halaman Koneksi modul")
    if kred is None or not hmac.compare_digest(kred.credentials, kunci):
        raise ApiError(401, "UNAUTHORIZED", "Header Authorization: Bearer <API key HRM> salah atau tidak ada")
