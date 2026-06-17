"""Console (dev) backend — prints messages to stdout instead of sending SMS."""
import logging

from .base import BaseNotifier

logger = logging.getLogger("elderlink.notifications")


class ConsoleBackend(BaseNotifier):
    def send_otp(self, phone: str, otp: str) -> None:
        logger.info("[ConsoleBackend] OTP for %s: %s", phone, otp)
        print(f"\n{'='*40}")
        print(f"  OTP for {phone}: {otp}")
        print(f"{'='*40}\n")

    def send_sms(self, phone: str, message: str) -> None:
        logger.info("[ConsoleBackend] SMS to %s: %s", phone, message)
        print(f"\n[SMS → {phone}]: {message}\n")
