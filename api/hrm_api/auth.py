import hashlib
import hmac
import time

import jwt
from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import SCOPE_MODUL
from .errors import ApiError
from .skema import Galat, TokenRequest, TokenResponse

router = APIRouter(tags=["Token"])
bearer = HTTPBearer(auto_error=False)


@router.post("/auth/token", response_model=TokenResponse, responses={401: {"model": Galat}})
def buat_token(body: TokenRequest, request: Request):
    """Client credentials: kelompok lain menukar client_id + client_secret dengan JWT."""
    client_id = body.client_id.upper()
    secret = request.app.state.cfg["CLIENT_SECRET"].get(client_id)
    if not secret or not hmac.compare_digest(secret, body.client_secret):
        raise ApiError(401, "INVALID_CLIENT", "client_id atau client_secret salah")

    sekarang = int(time.time())
    detik = request.app.state.cfg["JWT_MENIT"] * 60
    scope = " ".join(SCOPE_MODUL[client_id])
    token = jwt.encode(
        {"iss": "hrm", "sub": client_id, "scope": scope, "iat": sekarang, "exp": sekarang + detik},
        request.app.state.cfg["JWT_SECRET"], algorithm="HS256")
    return TokenResponse(access_token=token, expires_in=detik, scope=scope)


def butuh_scope(scope):
    """Dependency: cek JWT dan scope, lalu kembalikan nama modul pemanggil."""
    def cek(request: Request, kred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
        if kred is None:
            raise ApiError(401, "UNAUTHORIZED", "Header Authorization: Bearer <token> wajib ada")
        try:
            klaim = jwt.decode(kred.credentials, request.app.state.cfg["JWT_SECRET"],
                               algorithms=["HS256"], issuer="hrm")
        except jwt.PyJWTError:
            raise ApiError(401, "UNAUTHORIZED", "Token tidak valid atau sudah kedaluwarsa")
        if scope not in klaim["scope"].split():
            raise ApiError(403, "FORBIDDEN", f"Modul {klaim['sub']} tidak punya scope {scope}")
        return klaim["sub"]
    return cek


def tanda_tangan(secret, body_bytes):
    return "sha256=" + hmac.new(secret.encode(), body_bytes, hashlib.sha256).hexdigest()


def cek_tanda_tangan(secret, body_bytes, header):
    if not secret or not header:
        return False
    return hmac.compare_digest(tanda_tangan(secret, body_bytes), header)
