import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import APIRouter, FastAPI
from fastapi.concurrency import run_in_threadpool

from . import db
from .config import muat_config
from .errors import pasang_penanganan
from .skema import Kesehatan

DESKRIPSI = """
API modul HRM PT TelkoNusa Digital untuk kelompok CRM, SCM, dan Finance.

1. Minta token di `POST /api/v1/auth/token` dengan client_id dan client_secret dari kelompok HRM.
2. Kirim token di header `Authorization: Bearer <token>`.
3. Event dikirim ke `POST /api/v1/events` dengan header `X-Event-Source` dan `X-Signature`.

Waktu memakai ISO 8601 +07:00, uang dalam rupiah bulat.
"""


log = logging.getLogger(__name__)


async def jalankan_outbox(cfg):
    """Kirim event yang menunggu setiap beberapa detik, selama API menyala."""
    from .outbox import kirim_batch
    while True:
        try:
            n = await run_in_threadpool(kirim_batch, cfg)
            if n:
                log.info("%s event terkirim", n)
        except Exception:
            # Satu putaran gagal (misalnya database sedang sibuk) tidak boleh mematikan worker.
            log.exception("Putaran outbox gagal, dicoba lagi nanti")
        await asyncio.sleep(cfg.get("OUTBOX_JEDA_DETIK", 10))


def create_app(cfg=None):
    cfg = cfg or muat_config()
    logging.basicConfig(level=logging.INFO)

    @asynccontextmanager
    async def lifespan(app):
        db.buka_pool(cfg["DATABASE_URL"], cfg["DB_POOL_MAX"])
        tugas = asyncio.create_task(jalankan_outbox(cfg)) if cfg.get("OUTBOX_OTOMATIS") else None
        yield
        if tugas:
            tugas.cancel()
            with suppress(asyncio.CancelledError):
                await tugas
        db.tutup_pool()

    app = FastAPI(title="API HRM TelkoNusa", version="1.0.0", description=DESKRIPSI, lifespan=lifespan,
                  docs_url="/docs", openapi_url="/openapi.json")
    app.state.cfg = cfg
    pasang_penanganan(app)

    from .auth import router as r_auth
    from .routes_event import router as r_event
    from .routes_karyawan import router as r_karyawan
    from .routes_payroll import router as r_payroll

    api = APIRouter(prefix="/api/v1")

    @api.get("/health", response_model=Kesehatan, tags=["Lainnya"])
    def health():
        db.satu("select 1")
        return {"status": "ok", "module": "hrm", "database": "ok"}

    for r in (r_auth, r_karyawan, r_payroll, r_event):
        api.include_router(r)
    app.include_router(api)

    from .web import pasang_web
    pasang_web(app)
    return app
