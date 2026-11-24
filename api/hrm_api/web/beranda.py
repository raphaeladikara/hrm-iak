from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from .akses import pengguna_aktif

router = APIRouter(include_in_schema=False)


@router.get("/")
def beranda(request: Request, p=Depends(pengguna_aktif)):
    return HTMLResponse(f"<p>Halo {p.nama}</p>")
