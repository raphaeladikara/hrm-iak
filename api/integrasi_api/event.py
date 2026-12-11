"""Webhook masuk: semua event dari CRM, SCM, Finance dikirim ke POST /api/v1/events."""
from datetime import datetime

from fastapi import APIRouter, Header, Request
from fastapi.concurrency import run_in_threadpool
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from core import db, jejak
from core.errors import ApiError
from core.keamanan import cek_tanda_tangan
from integrasi_api.schemas import BalasanEvent, EventMasuk, Galat

router = APIRouter(tags=["Event"])


def proses_payroll_paid(conn, data, event_id):
    """Finance selesai mentransfer gaji. HRM mencatat hasil per karyawan."""
    kode = data.get("payroll_run_id")
    periode = conn.execute("select * from hrm.periode_payroll where kode_periode = %s for update",
                           (kode,)).fetchone()
    if not periode:
        raise ApiError(422, "PAYROLL_RUN_NOT_FOUND", f"Periode {kode} tidak ada")
    # Event bisa datang tidak berurutan, jadi cek status sekarang dulu.
    if periode["status_periode"] not in ("FINANCE_APPROVED", "PAID"):
        raise ApiError(409, "PAYROLL_NOT_APPROVED",
                       f"Payroll {kode} masih {periode['status_periode']}, belum bisa dibayar")

    for bayar in data.get("payments", []):
        status = {"PAID": "BERHASIL", "FAILED": "GAGAL"}.get(bayar.get("status"))
        if not status:
            raise ApiError(422, "VALIDATION_FAILED", "status pembayaran harus PAID atau FAILED")
        pk = conn.execute("select payroll_karyawan_id from hrm.payroll_karyawan "
                          "where periode_payroll_id = %s and karyawan_id = %s",
                          (periode["periode_payroll_id"], bayar.get("employee_id"))).fetchone()
        if not pk:
            raise ApiError(422, "EMPLOYEE_NOT_IN_PAYROLL", f"{bayar.get('employee_id')} tidak ada di {kode}")
        conn.execute("""
            insert into hrm.hasil_transfer_gaji
              (payroll_karyawan_id, status_transfer, ref_pembayaran_finance, event_id, tgl_transfer, alasan_gagal)
            values (%(pk)s, %(st)s, %(ref)s, %(ev)s, %(tgl)s, %(alasan)s)
            on conflict (payroll_karyawan_id) do update set
              status_transfer = case when hrm.hasil_transfer_gaji.status_transfer = 'GAGAL'
                                      and excluded.status_transfer = 'BERHASIL'
                                     then 'DIBAYAR_ULANG' else excluded.status_transfer end,
              ref_pembayaran_finance = excluded.ref_pembayaran_finance,
              event_id = excluded.event_id,
              tgl_transfer = excluded.tgl_transfer,
              alasan_gagal = excluded.alasan_gagal""",
            {"pk": pk["payroll_karyawan_id"], "st": status, "ref": bayar.get("payment_ref"),
             "ev": event_id, "tgl": bayar.get("paid_at"), "alasan": bayar.get("reason")})

    # Slip terbit untuk setiap karyawan yang gajinya sudah masuk rekening (rancangan: "payroll.paid -> slip terbit").
    conn.execute("""
        insert into hrm.slip_gaji (payroll_karyawan_id, nomor_slip, tgl_terbit, status_terbit)
        select pk.payroll_karyawan_id, 'SLIP-' || substr(%(kode)s, 5) || '-' || substr(pk.karyawan_id, 5), now(), 'TERBIT'
          from hrm.payroll_karyawan pk join hrm.hasil_transfer_gaji t using (payroll_karyawan_id)
         where pk.periode_payroll_id = %(pid)s and t.status_transfer in ('BERHASIL', 'DIBAYAR_ULANG')
        on conflict (payroll_karyawan_id) do update set status_terbit = 'TERBIT',
               tgl_terbit = coalesce(hrm.slip_gaji.tgl_terbit, excluded.tgl_terbit)""",
                 {"kode": kode, "pid": periode["periode_payroll_id"]})

    # Periode jadi PAID kalau semua karyawan sudah berhasil dibayar.
    belum = conn.execute("""
        select count(*) as n from hrm.payroll_karyawan pk
          left join hrm.hasil_transfer_gaji t using (payroll_karyawan_id)
         where pk.periode_payroll_id = %s
           and coalesce(t.status_transfer, 'MENUNGGU') not in ('BERHASIL','DIBAYAR_ULANG')""",
                         (periode["periode_payroll_id"],)).fetchone()["n"]
    if belum == 0 and periode["status_periode"] == "FINANCE_APPROVED":
        conn.execute("update hrm.periode_payroll set status_periode = 'PAID' where periode_payroll_id = %s",
                     (periode["periode_payroll_id"],))
    return "DIPROSES"


def cukup_dicatat(conn, data, event_id):
    # Event yang tidak mengubah data HRM saat itu juga. Isinya dipakai nanti,
    # misalnya komisi diambil lewat GET /commissions saat payroll dikunci tanggal 21,
    # dan workorder/ticket dipakai sebagai bahan KPI.
    return "DIPROSES"


PENANGAN = {
    ("FINANCE", "payroll.paid"): proses_payroll_paid,
    ("FINANCE", "commission.finalized"): cukup_dicatat,
    ("CRM", "subscription.terminated"): cukup_dicatat,
    ("CRM", "workorder.assigned"): cukup_dicatat,
    ("CRM", "workorder.completed"): cukup_dicatat,
    ("CRM", "ticket.created"): cukup_dicatat,
    ("CRM", "ticket.resolved"): cukup_dicatat,
}


def simpan_dan_proses(event: EventMasuk, sumber: str):
    with db.transaksi() as conn:
        baru = conn.execute("""
            insert into hrm.catatan_event (event_id, arah, jenis_event, versi, modul_mitra, correlation_id, payload)
            values (%s, 'MASUK', %s, %s, %s, %s, %s)
            on conflict (event_id) do nothing
            returning event_id""",
                            (event.event_id, event.event_type, event.version, sumber, event.correlation_id,
                             Jsonb(event.model_dump(mode="json")))).fetchone()
        if not baru:
            # Event yang sama sudah pernah diterima, jangan diproses dua kali.
            return {"event_id": event.event_id, "status": "DUPLICATE"}

        penangan = PENANGAN.get((sumber, event.event_type))
        status = penangan(conn, event.data, event.event_id) if penangan else "DIABAIKAN"
        conn.execute("update hrm.catatan_event set status_proses = %s, diproses_pada = %s where event_id = %s",
                     (status, datetime.now().astimezone(), event.event_id))
    return {"event_id": event.event_id, "status": status}


@router.post("/events", response_model=BalasanEvent,
             responses={401: {"model": Galat}, 409: {"model": Galat}, 422: {"model": Galat}},
             openapi_extra={"requestBody": {"required": True, "content": {
                 "application/json": {"schema": EventMasuk.model_json_schema()}}}})
async def terima_event(request: Request,
                       x_event_source: str = Header("", description="CRM, SCM, atau FINANCE"),
                       x_signature: str | None = Header(None, description="sha256=<HMAC SHA-256 dari body>")):
    """Webhook untuk event dari kelompok lain. Body ditandatangani HMAC dengan secret webhook masing-masing.
    event_id yang sama hanya diproses sekali."""
    # Body mentah dibutuhkan untuk mencocokkan HMAC, jadi tidak di-parse otomatis oleh FastAPI.
    raw = await request.body()
    sumber = x_event_source.upper()
    secret = request.app.state.cfg["WEBHOOK_SECRET"].get(sumber)
    if not cek_tanda_tangan(secret, raw, x_signature):
        if sumber in request.app.state.cfg["WEBHOOK_SECRET"]:
            jejak.catat(request.app, sumber, "event",
                        "WEBHOOK_SECRET belum diisi di .env" if not secret else "tanda tangan HMAC tidak cocok", False)
        raise ApiError(401, "INVALID_SIGNATURE", "Tanda tangan HMAC tidak cocok")
    try:
        event = EventMasuk.model_validate_json(raw)
    except ValidationError as e:
        raise ApiError(422, "VALIDATION_FAILED", "Format event salah",
                       {"errors": [{"field": ".".join(map(str, err["loc"])), "message": err["msg"]}
                                   for err in e.errors()]})
    if event.source.upper() != sumber:
        raise ApiError(422, "VALIDATION_FAILED", "source di body berbeda dengan header X-Event-Source")
    hasil = await run_in_threadpool(simpan_dan_proses, event, sumber)
    jejak.catat(request.app, sumber, "event", f"{event.event_type} ({hasil['status']})")
    return hasil
