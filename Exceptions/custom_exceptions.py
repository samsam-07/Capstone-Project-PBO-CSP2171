"""Hirarki Custom Exception untuk sistem E-Commerce.

Struktur:
    ECommerceError (Exception)
    ├── ValidationError
    │   ├── InvalidPriceError
    │   ├── InvalidStockError
    │   └── InvalidDiscountError
    ├── InsufficientStockError
    ├── PaymentFailedError
    ├── EntityNotFoundError
    └── PersistenceError
"""

from __future__ import annotations


class ECommerceError(Exception):
    """Kelas induk semua eksepsi aplikasi."""


class ValidationError(ECommerceError):
    """Masukan data tidak memenuhi aturan validasi."""


class InvalidPriceError(ValidationError):
    """Harga produk negatif atau bukan angka."""

    def __init__(self, value: object) -> None:
        super().__init__(f"Harga tidak valid: {value!r} (harus angka >= 0).")
        self.value = value


class InvalidStockError(ValidationError):
    """Stok negatif atau bukan bilangan bulat."""

    def __init__(self, value: object) -> None:
        super().__init__(f"Stok tidak valid: {value!r} (harus bilangan bulat >= 0).")
        self.value = value


class InvalidDiscountError(ValidationError):
    """Persentase diskon di luar rentang 0-100."""

    def __init__(self, value: object) -> None:
        super().__init__(f"Diskon tidak valid: {value!r} (harus 0-100).")
        self.value = value


class InsufficientStockError(ECommerceError):
    """Stok produk tidak mencukupi untuk jumlah yang dipesan."""

    def __init__(self, product_name: str, requested: int, available: int) -> None:
        super().__init__(
            f"Stok '{product_name}' tidak cukup: diminta {requested}, "
            f"tersedia {available}."
        )
        self.product_name = product_name
        self.requested = requested
        self.available = available


class PaymentFailedError(ECommerceError):
    """Pembayaran ditolak oleh payment gateway."""

    def __init__(self, method: str, reason: str) -> None:
        super().__init__(f"Pembayaran via {method} gagal: {reason}")
        self.method = method
        self.reason = reason


class EntityNotFoundError(ECommerceError):
    """Produk, pelanggan, atau pesanan tidak ditemukan."""

    def __init__(self, entity: str, key: str) -> None:
        super().__init__(f"{entity} dengan kode '{key}' tidak ditemukan.")
        self.entity = entity
        self.key = key


class PersistenceError(ECommerceError):
    """Gagal membaca atau menulis berkas penyimpanan."""
