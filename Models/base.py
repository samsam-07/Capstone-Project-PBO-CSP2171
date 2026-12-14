"""Kelas induk abstrak (kontrak antarmuka) sistem pembayaran."""

from __future__ import annotations

from abc import ABC, abstractmethod


class PaymentGateway(ABC):
    """Kontrak yang wajib di-override oleh semua metode pembayaran."""

    def __init__(self, account_holder: str) -> None:
        self.account_holder: str = account_holder

    @abstractmethod
    def process_payment(self, amount: float) -> bool:
        """Proses pembayaran. Return True jika berhasil.

        Raises:
            PaymentFailedError: jika pembayaran ditolak.
        """

    @property
    @abstractmethod
    def method_name(self) -> str:
        """Nama metode pembayaran untuk pencatatan pesanan."""

    def describe(self) -> str:
        """Metode konkret yang diwarisi apa adanya oleh kelas anak."""
        return f"{self.method_name} milik {self.account_holder}"
