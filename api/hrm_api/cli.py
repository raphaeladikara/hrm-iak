"""Perintah di luar server API.

    py -m hrm_api.cli kirim-event            worker outbox, kirim event tiap 10 detik
    py -m hrm_api.cli kirim-event --sekali   kirim satu batch lalu berhenti
    py -m hrm_api.cli tarik-finance PAY-2026-12
    py -m hrm_api.cli ekspor-openapi openapi.json
"""
import argparse
import json
import time

from . import db
from .config import muat_config


def main():
    parser = argparse.ArgumentParser(prog="hrm_api.cli")
    sub = parser.add_subparsers(dest="perintah", required=True)
    p = sub.add_parser("kirim-event")
    p.add_argument("--sekali", action="store_true")
    p = sub.add_parser("tarik-finance")
    p.add_argument("kode_periode")
    p = sub.add_parser("ekspor-openapi")
    p.add_argument("file")
    args = parser.parse_args()

    if args.perintah == "ekspor-openapi":
        # Tidak butuh database; konfigurasi palsu cukup untuk membuat skema OpenAPI.
        from . import create_app
        palsu = {"DATABASE_URL": "", "DB_POOL_MAX": 1, "JWT_SECRET": "x" * 32, "JWT_MENIT": 60}
        with open(args.file, "w", encoding="utf8") as f:
            json.dump(create_app(palsu).openapi(), f, indent=2, ensure_ascii=False)
        print(f"OpenAPI ditulis ke {args.file}")
        return

    cfg = muat_config()
    db.buka_pool(cfg["DATABASE_URL"], cfg["DB_POOL_MAX"])
    try:
        if args.perintah == "kirim-event":
            from .outbox import kirim_batch
            while True:
                print(f"{kirim_batch(cfg)} event terkirim")
                if args.sekali:
                    break
                time.sleep(10)
        elif args.perintah == "tarik-finance":
            from .payroll_finance import tarik_komponen_finance
            print(tarik_komponen_finance(cfg, args.kode_periode))
    finally:
        db.tutup_pool()


if __name__ == "__main__":
    main()
