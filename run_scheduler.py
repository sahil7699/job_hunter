"""
run_scheduler.py
Alternative to cron: keeps the script running and fires job_hunter daily.
Run with: python run_scheduler.py
"""

import schedule
import time
import logging
from job_hunter import run

log = logging.getLogger(__name__)

# ── Schedule time (24h format, local timezone) ────────────────────────────────
RUN_AT = "09:00"   # ← Change to whatever time you want the daily alert

schedule.every().day.at(RUN_AT).do(run)

log.info(f"Scheduler started. Job hunter will run daily at {RUN_AT}.")
run()  # also run immediately on start

while True:
    schedule.run_pending()
    time.sleep(60)
