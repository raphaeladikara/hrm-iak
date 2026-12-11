"""Cek JWT + scope untuk API integrasi, dan tanda tangan HMAC webhook."""
import hashlib
import hmac

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core import jejak
from core.errors import ApiError

bearer = HTTPBearer(auto_error=False)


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
            jejak.catat(request.app, klaim["sub"], "api", f"{request.method} {request.url.path} (403)", False)
            raise ApiError(403, "FORBIDDEN", f"Modul {klaim['sub']} tidak punya scope {scope}")
        jejak.catat(request.app, klaim["sub"], "api", f"{request.method} {request.url.path}")
        return klaim["sub"]
    return cek


def tanda_tangan(secret, body_bytes):
    return "sha256=" + hmac.new(secret.encode(), body_bytes, hashlib.sha256).hexdigest()


def cek_tanda_tangan(secret, body_bytes, header):
    if not secret or not header:
        return False
    return hmac.compare_digest(tanda_tangan(secret, body_bytes), header)
