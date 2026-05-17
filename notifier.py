"""
notifier.py
Sends job alerts via Telegram Bot and/or WhatsApp (via Twilio or CallMeBot).
"""

import os
import logging
import requests
from urllib.parse import quote

log = logging.getLogger(__name__)


class Notifier:
    def __init__(self):
        # ── Telegram ──────────────────────────────────────────────────────────
        self.tg_token   = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.tg_chat_id = os.getenv("TELEGRAM_CHAT_ID", "")

        # ── WhatsApp via Twilio ───────────────────────────────────────────────
        self.twilio_sid   = os.getenv("TWILIO_ACCOUNT_SID", "")
        self.twilio_token = os.getenv("TWILIO_AUTH_TOKEN", "")
        self.twilio_from  = os.getenv("TWILIO_WHATSAPP_FROM", "")   # e.g. whatsapp:+14155238886
        self.twilio_to    = os.getenv("TWILIO_WHATSAPP_TO", "")     # e.g. whatsapp:+919876543210

        # ── WhatsApp via CallMeBot (free, no Twilio needed) ───────────────────
        self.cmb_phone   = os.getenv("CALLMEBOT_PHONE", "")         # e.g. +919876543210
        self.cmb_api_key = os.getenv("CALLMEBOT_API_KEY", "")

    # ─────────────────────────────────────────────────────────────────────────

    def send(self, jobs: list[dict]):
        """Send all new jobs. Splits into chunks to stay within message limits."""
        chunks = self._chunk(jobs, size=10)

        for i, chunk in enumerate(chunks):
            header = f"🔍 *SDET Job Alerts* — {len(jobs)} new openings found!\n" if i == 0 else ""
            message = header + self._format(chunk, offset=i * 10)

            if self.tg_token and self.tg_chat_id:
                self._send_telegram(message)

            if self.twilio_sid and self.twilio_to:
                self._send_whatsapp_twilio(message)
            elif self.cmb_phone and self.cmb_api_key:
                self._send_whatsapp_callmebot(message)

    # ─── Formatters ──────────────────────────────────────────────────────────

    def _format(self, jobs: list[dict], offset: int = 0) -> str:
        lines = []
        for idx, job in enumerate(jobs, start=offset + 1):
            score_bar = self._score_bar(job["match_score"])
            lines.append(
                f"\n*{idx}. {job['company']}*\n"
                f"📌 {job['title']}\n"
                f"📍 {job['location']}\n"
                f"📅 Posted: {job.get('posted', 'N/A')}\n"
                f"🎯 Match: {score_bar} {job['match_score']}%\n"
                f"🔗 {job['url']}"
            )
        return "\n".join(lines)

    def _score_bar(self, score: int) -> str:
        filled = round(score / 10)
        return "🟩" * filled + "⬜" * (10 - filled)

    def _chunk(self, lst: list, size: int) -> list[list]:
        return [lst[i:i + size] for i in range(0, len(lst), size)]

    # ─── Telegram ────────────────────────────────────────────────────────────

    def _send_telegram(self, text: str):
        url = f"https://api.telegram.org/bot{self.tg_token}/sendMessage"
        payload = {
            "chat_id": self.tg_chat_id,
            "text": text,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        }
        try:
            r = requests.post(url, json=payload, timeout=10)
            r.raise_for_status()
            log.info("✅ Telegram message sent.")
        except Exception as e:
            log.error(f"Telegram send failed: {e}")

    # ─── WhatsApp via Twilio ──────────────────────────────────────────────────

    def _send_whatsapp_twilio(self, text: str):
        from twilio.rest import Client
        try:
            client = Client(self.twilio_sid, self.twilio_token)
            client.messages.create(
                body=text,
                from_=self.twilio_from,
                to=self.twilio_to,
            )
            log.info("✅ WhatsApp (Twilio) message sent.")
        except Exception as e:
            log.error(f"Twilio WhatsApp send failed: {e}")

    # ─── WhatsApp via CallMeBot (free alternative) ────────────────────────────

    def _send_whatsapp_callmebot(self, text: str):
        """
        Free WhatsApp API via CallMeBot.
        Setup: https://www.callmebot.com/blog/free-api-whatsapp-messages/
        """
        encoded = quote(text)
        url = (
            f"https://api.callmebot.com/whatsapp.php"
            f"?phone={self.cmb_phone}&text={encoded}&apikey={self.cmb_api_key}"
        )
        try:
            r = requests.get(url, timeout=10)
            r.raise_for_status()
            log.info("✅ WhatsApp (CallMeBot) message sent.")
        except Exception as e:
            log.error(f"CallMeBot WhatsApp send failed: {e}")
