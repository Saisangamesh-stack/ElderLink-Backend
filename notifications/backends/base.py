"""Abstract Notifier interface — all backends must implement this."""
from abc import ABC, abstractmethod


class BaseNotifier(ABC):
    @abstractmethod
    def send_otp(self, phone: str, otp: str) -> None:
        """Send a 6-digit OTP to `phone`."""

    @abstractmethod
    def send_sms(self, phone: str, message: str) -> None:
        """Send an arbitrary SMS to `phone`."""
