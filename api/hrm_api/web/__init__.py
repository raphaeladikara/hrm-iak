"""Dashboard web HRMS. Dipasang ke aplikasi FastAPI yang sama dengan API integrasi."""
from urllib.parse import quote

from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from .sesi import PembatasLogin
from .tampilan import AKAR, render

JUDUL_GALAT = {
    400: ("Formulir tidak bisa diproses", "Muat ulang halaman lalu coba lagi."),
    403: ("Halaman ini bukan untuk peran Anda", "Menu yang Anda buka tidak termasuk hak akses akun ini."),
    404: ("Halaman tidak ditemukan", "Alamatnya mungkin salah ketik atau halamannya sudah dipindah."),
    500: ("Server sedang bermasalah", "Coba lagi sebentar lagi. Kalau masih gagal, kabari Staf HR."),
}


def halaman_galat(request, kode, pesan=None):
    judul, teks = JUDUL_GALAT.get(kode, JUDUL_GALAT[500])
    if kode == 500:
        # Jangan memuat menu (butuh database) di halaman galat server.
        request.state.pengguna = None
    return render(request, "galat.html", status=kode, judul=judul, teks=pesan or teks, kode=kode)


def pasang_web(app):
    from . import akun, beranda, halaman_masuk, hr, integrasi, karyawan, keputusan, payroll, persetujuan, placeholder, saya
    from .akses import PerluMasuk

    app.state.pembatas_login = PembatasLogin()
    app.state.halaman_galat = halaman_galat
    app.mount("/static", StaticFiles(directory=str(AKAR / "static")), name="static")
    for modul in (halaman_masuk, beranda, akun, integrasi, karyawan, keputusan, persetujuan, saya, hr, payroll, placeholder):
        app.include_router(modul.router)

    @app.exception_handler(PerluMasuk)
    async def perlu_masuk(request, e: PerluMasuk):
        return RedirectResponse(f"/masuk?lanjut={quote(e.lanjut)}", status_code=303)
