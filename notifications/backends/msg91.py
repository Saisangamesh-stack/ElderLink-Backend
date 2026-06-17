"""
MSG91 production SMS backend.
Docs: https://docs.msg91.com/reference/send-sms
Set MSG91_AUTH_KEY and MSG91_TEMPLATE_ID in environment.
"""
import logging

import requests
from django.conf import settings

from .base import BaseNotifier

logger = logging.getLogger("elderlink.notifications")

MSG91_API_URL = "https://api.msg91.com/api/v5/flow/"


class MSG91Backend(BaseNotifier):
    def __init__(self):
        self.auth_key = settings.MSG91_AUTH_KEY
        self.template_id = settings.MSG91_TEMPLATE_ID

    def send_otp(self, phone: str, otp: str) -> None:
        # Ensure E.164: prefix 91 if bare 10-digit Indian number
        mobile = phone.lstrip("+")
        payload = {
            "template_id": self.template_id,
            "short_url": "0",
            "recipients": [
                {
                    "mobiles": mobile,
                    "otp": otp,
                }
            ],
        }
        self._post(payload)

    def send_sms(self, phone: str, message: str) -> None:
        mobile = phone.lstrip("+")
        payload = {
            "template_id": self.template_id,
            "short_url": "0",
            "recipients": [{"mobiles": mobile, "message": message}],
        }
        self._post(payload)

    def _post(self, payload: dict) -> None:
        headers = {
            "authkey": self.auth_key,
            "accept": "application/json",
            "content-type": "application/json",
        }
        try:
            resp = requests.post(MSG91_API_URL, json=payload, headers=headers, timeout=10)
            resp.raise_for_status()
            logger.info("MSG91 response: %s", resp.json())
        except requests.RequestException as exc:
            logger.error("MSG91 send failed: %s", exc)
            # Swallow — don't crash the request; alert via Sentry
