"""Kelas domain konkret: Product, Customer, Order, OrderItem, dan gateway."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from exceptions.custom_exceptions import (
    EntityNotFoundError,
    InsufficientStockError,
    InvalidDiscountError,
    InvalidPriceError,
    InvalidStockError,
    PaymentFailedError,
    ValidationError,
)
from models.base import PaymentGateway

TAX_RATE: float = 0.11  # PPN 11%


# --------------------------------------------------------------------------
# Pewarisan: implementasi konkret PaymentGateway
# --------------------------------------------------------------------------
class CreditCardPayment(PaymentGateway):
    """Pembayaran kartu kredit dengan batas limit."""

    def __init__(self, account_holder: str, card_number: str, credit_limit: float) -> None:
        super().__init__(account_holder)
        self.card_number: str = card_number
        self.credit_limit: float = credit_limit

    @property
    def method_name(self) -> str:
        return "CreditCard"

    def process_payment(self, amount: float) -> bool:
        if amount <= 0:
            raise PaymentFailedError(self.method_name, "nominal harus lebih dari 0")
        if not re.fullmatch(r"\d{16}", self.card_number):
            raise PaymentFailedError(self.method_name, "nomor kartu harus 16 digit")
        if amount > self.credit_limit:
            raise PaymentFailedError(
                self.method_name,
                f"melebihi limit kartu (limit {self.credit_limit:,.0f})",
            )
        self.credit_limit -= amount
        return True


class EWalletPayment(PaymentGateway):
    """Pembayaran dompet digital berbasis saldo."""

    def __init__(self, account_holder: str, phone: str, balance: float) -> None:
        super().__init__(account_holder)
        self.phone: str = phone
        self.balance: float = balance

    @property
    def method_name(self) -> str:
        return "EWallet"

    def process_payment(self, amount: float) -> bool:
        if amount <= 0:
            raise PaymentFailedError(self.method_name, "nominal harus lebih dari 0")
        if amount > self.balance:
            raise PaymentFailedError(
                self.method_name,
                f"saldo tidak cukup (saldo {self.balance:,.0f})",
            )
        self.balance -= amount
        return True


# --------------------------------------------------------------------------
# Customer
# --------------------------------------------------------------------------
class Customer:
    """Pelanggan toko online."""

    _EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

    def __init__(self, customer_id: str, name: str, email: str) -> None:
        if not name.strip():
            raise ValidationError("Nama pelanggan tidak boleh kosong.")
        self.customer_id: str = customer_id
        self.name: str = name.strip()
        self.__email: str = ""
        self.email = email  # melewati setter ter-validasi

    @property
    def email(self) -> str:
        return self.__email

    @email.setter
    def email(self, value: str) -> None:
        if not self.is_valid_email(value):
            raise ValidationError(f"Format email tidak valid: {value!r}")
        self.__email = value

    @staticmethod
    def is_valid_email(value: str) -> bool:
        return bool(Customer._EMAIL_PATTERN.fullmatch(value))

    def to_dict(self) -> dict[str, Any]:
        return {"customer_id": self.customer_id, "name": self.name, "email": self.email}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Customer:
        return cls(data["customer_id"], data["name"], data["email"])


# --------------------------------------------------------------------------
# Product (Enkapsulasi + Class/Static Method)
# --------------------------------------------------------------------------
class Product:
    """Produk dengan harga dan stok yang dilindungi."""

    def __init__(self, sku: str, name: str, price: float, stock: int) -> None:
        self.sku: str = sku
        self.name: str = name
        self.__price: float = 0.0
        self.__stock: int = 0
        self.price = price  # setter ter-validasi
        self.stock = stock  # setter ter-validasi

    # --- Getter / Setter ter-validasi ---
    @property
    def price(self) -> float:
        return self.__price

    @price.setter
    def price(self, value: float) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise InvalidPriceError(value)
        self.__price = float(value)

    @property
    def stock(self) -> int:
        return self.__stock

    @stock.setter
    def stock(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise InvalidStockError(value)
        self.__stock = value

    # --- Instance method ---
    def reduce_stock(self, quantity: int) -> None:
        if quantity <= 0:
            raise InvalidStockError(quantity)
        if quantity > self.__stock:
            raise InsufficientStockError(self.name, quantity, self.__stock)
        self.__stock -= quantity

    def restore_stock(self, quantity: int) -> None:
        if quantity <= 0:
            raise InvalidStockError(quantity)
        self.__stock += quantity

    # --- Class method (factory) ---
    @classmethod
    def create_discounted_product(
        cls, sku: str, name: str, original_price: float, stock: int, discount_percent: float
    ) -> Product:
        if not isinstance(discount_percent, (int, float)) or not 0 <= discount_percent <= 100:
            raise InvalidDiscountError(discount_percent)
        discounted = original_price * (1 - discount_percent / 100)
        return cls(sku, f"{name} (Diskon {discount_percent:g}%)", discounted, stock)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Product:
        return cls(data["sku"], data["name"], data["price"], data["stock"])

    def to_dict(self) -> dict[str, Any]:
        return {"sku": self.sku, "name": self.name, "price": self.price, "stock": self.stock}

    def __str__(self) -> str:
        return f"[{self.sku}] {self.name} - Rp{self.price:,.0f} (stok {self.stock})"


# --------------------------------------------------------------------------
# Order & OrderItem (Composition + Aggregation)
# --------------------------------------------------------------------------
class OrderItem:
    """Bagian dari Order. Dibuat internal oleh Order (Composition)."""

    def __init__(self, product: Product, quantity: int, unit_price: float | None = None) -> None:
        if quantity <= 0:
            raise InvalidStockError(quantity)
        self.product: Product = product  # Aggregation: referensi ke produk luar
        self.quantity: int = quantity
        self.unit_price: float = product.price if unit_price is None else unit_price

    @property
    def subtotal(self) -> float:
        return self.unit_price * self.quantity


class Order:
    """Pesanan: memiliki OrderItem (composition) dan merujuk Customer/Product (aggregation)."""

    STATUS_PENDING = "PENDING"
    STATUS_PAID = "PAID"
    STATUS_FAILED = "FAILED"

    def __init__(self, order_id: str, customer: Customer, created_at: str | None = None) -> None:
        self.order_id: str = order_id
        self.customer: Customer = customer  # Aggregation
        self.created_at: str = created_at or datetime.now().isoformat(timespec="seconds")
        self.status: str = self.STATUS_PENDING
        self.payment_method: str = ""
        self._items: list[OrderItem] = []  # Composition: dibuat & dikelola Order

    @property
    def items(self) -> tuple[OrderItem, ...]:
        return tuple(self._items)

    def add_item(self, product: Product, quantity: int) -> OrderItem:
        """OrderItem dibuat di dalam Order (Composition)."""
        item = OrderItem(product, quantity)
        self._items.append(item)
        return item

    @property
    def subtotal(self) -> float:
        return sum(item.subtotal for item in self._items)

    @property
    def tax(self) -> float:
        return self.calculate_tax(self.subtotal)

    @property
    def total(self) -> float:
        return self.subtotal + self.tax

    @staticmethod
    def calculate_tax(amount: float, rate: float = TAX_RATE) -> float:
        if amount < 0 or rate < 0:
            raise ValidationError("Nominal dan tarif pajak tidak boleh negatif.")
        return round(amount * rate, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "order_id": self.order_id,
            "customer_id": self.customer.customer_id,
            "created_at": self.created_at,
            "status": self.status,
            "payment_method": self.payment_method,
            "items": [
                {"sku": i.product.sku, "quantity": i.quantity, "unit_price": i.unit_price}
                for i in self._items
            ],
        }

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
        customers: dict[str, Customer],
        products: dict[str, Product],
    ) -> Order:
        customer = customers.get(data["customer_id"])
        if customer is None:
            raise EntityNotFoundError("Pelanggan", data["customer_id"])
        order = cls(data["order_id"], customer, data["created_at"])
        order.status = data["status"]
        order.payment_method = data["payment_method"]
        for raw in data["items"]:
            product = products.get(raw["sku"])
            if product is None:
                raise EntityNotFoundError("Produk", raw["sku"])
            order._items.append(OrderItem(product, raw["quantity"], raw["unit_price"]))
        return order
