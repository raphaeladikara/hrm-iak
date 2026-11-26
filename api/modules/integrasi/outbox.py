"""Worker outbox: mengirim event dari hrm.catatan_event ke webhook kelompok lain."""
import json
import logging
from datetime import datetime, timedelta

import requests

from core import db
from core.keamanan import tanda_tangan

log = logging.getLogger(__name__)

JEDA_ULANG = [timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=15)]


def tujuan_event(modul_mitra, cfg):
    daftar = ["CRM", "SCM", "FINANCE"] if modul_mitra == "SEMUA" else [modul_mitra]
    return [m for m in daftar if cfg["WEBHOOK_URL"].get(m)]


def kirim_satu(event, cfg):
    """Kirim ke semua tujuan. Penerima wajib mengabaikan event_id yang sudah pernah diterima,
    jadi kalau satu tujuan gagal, mengirim ulang ke semua tujuan tetap aman."""
    body = json.dumps(event["payload"], separators=(",", ":")).encode()
    galat = []
    for modul in tujuan_event(event["modul_mitra"], cfg):
        try:
            resp = requests.post(cfg["WEBHOOK_URL"][modul], data=body, timeout=10, headers={
                "Content-Type": "application/json",
                "X-Event-Source": "HRM",
                "X-Signature": tanda_tangan(cfg["WEBHOOK_SECRET"][modul], body),
                "X-Correlation-Id": event["correlation_id"] or event["event_id"],
            })
            if resp.status_code >= 300:
                galat.append(f"{modul}: HTTP {resp.status_code}")
        except requests.RequestException as e:
            galat.append(f"{modul}: {e.__class__.__name__}")
    return galat


def kirim_batch(cfg, batas=20):
    terkirim = 0
    with db.transaksi() as conn:
        # skip locked supaya dua worker tidak mengirim event yang sama
        events = conn.execute("""
            select * from hrm.catatan_event
             where arah = 'KELUAR' and status_proses in ('MENUNGGU','GAGAL')
               and coalesce(coba_lagi_pada, now()) <= now()
             order by dibuat_pada
             limit %s
             for update skip locked""", (batas,)).fetchall()

        for ev in events:
            galat = kirim_satu(ev, cfg)
            sekarang = datetime.now().astimezone()
            if not galat:
                conn.execute("""update hrm.catatan_event
                                   set status_proses = 'TERKIRIM', diproses_pada = %s, pesan_galat = null
                                 where event_id = %s""", (sekarang, ev["event_id"]))
                terkirim += 1
                continue
            percobaan = ev["jumlah_percobaan"] + 1
            habis = percobaan > len(JEDA_ULANG)
            conn.execute("""update hrm.catatan_event
                               set status_proses = %s, jumlah_percobaan = %s,
                                   coba_lagi_pada = %s, pesan_galat = %s
                             where event_id = %s""",
                         ("DEAD_LETTER" if habis else "GAGAL", percobaan,
                          None if habis else sekarang + JEDA_ULANG[percobaan - 1],
                          "; ".join(galat), ev["event_id"]))
            log.warning("Event %s gagal (%s): %s", ev["event_id"], percobaan, galat)
    return terkirim
