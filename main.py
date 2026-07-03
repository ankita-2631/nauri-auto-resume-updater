"""Entry point: schedules the Naukri profile update to run daily at a set time.

Usage:
  python main.py            # start the scheduler (runs daily at RUN_TIME)
  python main.py --now      # run one update immediately, then exit
  python main.py --now-loop # run once immediately, then keep the daily schedule
"""
from __future__ import annotations

import argparse
import getpass
import logging
import os
import sys
import time

import keyring
import schedule

from config import KEYRING_SERVICE, Config, ConfigError
from naukri import run_update


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("naukri_updater.log", encoding="utf-8"),
        ],
    )


def _safe_run(cfg: Config) -> None:
    """Run an update without letting an exception kill the scheduler loop."""
    try:
        run_update(cfg)
    except Exception:  # noqa: BLE001
        logging.getLogger("main").error("Update run raised an error; will retry next cycle.")


def _set_password() -> int:
    """Store the Naukri password in the OS credential store (encrypted)."""
    email = os.getenv("NAUKRI_EMAIL", "").strip()
    if not email:
        print("Set NAUKRI_EMAIL in your .env first, then re-run --set-password.")
        return 1
    password = getpass.getpass(f"Enter Naukri password for {email} (hidden): ")
    if not password:
        print("No password entered; nothing was stored.")
        return 1
    keyring.set_password(KEYRING_SERVICE, email, password)
    print(
        "Password stored securely in the OS credential store.\n"
        "You can now remove NAUKRI_PASSWORD from your .env file."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Naukri.com daily profile freshness updater.")
    parser.add_argument("--now", action="store_true", help="Run once immediately and exit.")
    parser.add_argument(
        "--now-loop",
        action="store_true",
        help="Run once immediately, then continue on the daily schedule.",
    )
    parser.add_argument(
        "--set-password",
        action="store_true",
        help="Securely store your Naukri password in the OS credential store and exit.",
    )
    args = parser.parse_args()

    if args.set_password:
        return _set_password()

    _configure_logging()
    log = logging.getLogger("main")

    try:
        cfg = Config.load()
    except ConfigError as exc:
        log.error(str(exc))
        log.error("Copy .env.example to .env and fill in your values.")
        return 1

    if args.now:
        log.info("Running a single update now (--now).")
        _safe_run(cfg)
        return 0

    # Run at the top and bottom of every hour (i.e. every half hour).
    schedule.every().hour.at(":00").do(_safe_run, cfg)
    schedule.every().hour.at(":30").do(_safe_run, cfg)
    log.info("Scheduled Naukri update every half hour (at :00 and :30, local time).")

    if args.now_loop:
        log.info("Running an initial update now (--now-loop).")
        _safe_run(cfg)

    log.info("Scheduler is running. Press Ctrl+C to stop.")
    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        log.info("Scheduler stopped by user.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
