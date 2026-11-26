"""Password, token sesi web, dan pembatas percobaan login."""
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque

import jwt

COOKIE_SESI = "hrm_sesi"
AUD = "web"
ISS = "hrm-web"
DURASI_DETIK = 8 * 3600
_N, _R, _P = 2 ** 14, 8, 1


def hash_password(password):
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${h.hex()}"


def cek_password(password, tersimpan):
    try:
        _, n, r, p, salt, h = tersimpan.split("$")
        hitung = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt),
                                n=int(n), r=int(r), p=int(p), dklen=len(h) // 2)
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(hitung.hex(), h)


def buat_token_sesi(pengguna_id, secret, sekarang=None):
    t = int(sekarang if sekarang is not None else time.time())
    klaim = {"sub": str(pengguna_id), "aud": AUD, "iss": ISS, "iat": t, "exp": t + DURASI_DETIK}
    return jwt.encode(klaim, secret, algorithm="HS256")


def baca_token_sesi(token, secret):
    """Kembalikan pengguna_id, atau None kalau token tidak sah, kedaluwarsa, atau token API."""
    try:
        klaim = jwt.decode(token, secret, algorithms=["HS256"], audience=AUD, issuer=ISS)
        return int(klaim["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


class PembatasLogin:
    """Tahan username setelah `batas` kali gagal dalam `jendela` detik, selama `tahan` detik.
    Disimpan di memori proses: cukup untuk satu server di laptop."""

    def __init__(self, batas=5, jendela=600, tahan=600):
        self.batas, self.jendela, self.tahan = batas, jendela, tahan
        self.gagal = defaultdict(deque)
        self.ditahan = {}

    def boleh(self, username, sekarang=None):
        now = time.monotonic() if sekarang is None else sekarang
        sampai = self.ditahan.get(username)
        return not (sampai and now < sampai)

    def catat_gagal(self, username, sekarang=None):
        now = time.monotonic() if sekarang is None else sekarang
        q = self.gagal[username]
        q.append(now)
        while q and now - q[0] > self.jendela:
            q.popleft()
        if len(q) >= self.batas:
            self.ditahan[username] = now + self.tahan
            q.clear()

    def reset(self, username):
        self.gagal.pop(username, None)
        self.ditahan.pop(username, None)
