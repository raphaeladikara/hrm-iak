"""Titik masuk aplikasi: dashboard web dan API kecil /api/v1 untuk Finance, dalam satu FastAPI.

Jalankan dengan: uvicorn main:create_app --factory --port 5000 (atau start.bat)
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core import db
from core.config import muat_config
from core.errors import pasang_penanganan

DESKRIPSI = """
API modul HRM PT TelkoNusa Digital. Integrasinya cuma dua:

- **Finance (payroll)**: HRM mengirim rincian pembayaran gaji ke `POST /api/v1/payroll-requests` milik Finance,
  lalu mengambil invoice dari `GET /api/v1/payroll-requests/{payroll_id}`. Finance juga bisa menarik rincian
  yang sama dari `GET /api/v1/payroll/{payroll_id}` di sini.
- **CRM (KPI)**: HRM mengambil nilai KPI dari `GET /api/v1/kpi?employee_id=&period=` milik CRM.

Autentikasi: `Authorization: Bearer <API key>`. Uang dalam rupiah bulat.
"""


def create_app(cfg=None):
    cfg = cfg or muat_config()
    logging.basicConfig(level=logging.INFO)

    @asynccontextmanager
    async def lifespan(app):
        db.buka_pool(cfg["DATABASE_URL"], cfg["DB_POOL_MAX"])
        yield
        db.tutup_pool()

    app = FastAPI(title="API HRM TelkoNusa", version="2.0.0", description=DESKRIPSI, lifespan=lifespan,
                  docs_url="/docs", openapi_url="/openapi.json")
    app.state.cfg = cfg
    pasang_penanganan(app)
    # Web kelompok lain boleh memanggil API dari browser; cookie tidak ikut, jadi sesi dashboard tetap aman.
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["GET"],
                       allow_headers=["Authorization", "ngrok-skip-browser-warning"])

    from integrasi_api.router import router as api_v1
    app.include_router(api_v1)

    from web import pasang_web
    pasang_web(app)
    return app
