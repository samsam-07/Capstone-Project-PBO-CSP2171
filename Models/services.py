"""Service layer: mengoordinasikan Product, Customer, Order, dan pembayaran."""

from __future__ import annotations

from typing import Any

from exceptions.custom_exceptions import (
    ECommerceError,
    EntityNotFoundError,
    PersistenceError,
    ValidationError,
)
from models.base import PaymentGateway
from models.domain import Customer, Order, Product
from storage.persistence import JsonStorage


class OrderService:
    """Pemroses utama alur transaksi belanja."""

    def __init__(self) -> None:
        self.products: dict[str, Product] = {}
        self.customers: dict[str, Customer] = {}
        self.orders: dict[str, Order] = {}
        self.audit_log: list[str] = []

    # --- Registrasi ---
    def add_product(self, product: Product) -> None:
        if product.sku in self.products:
            raise ValidationError(f"SKU '{product.sku}' sudah terdaftar.")
        self.products[product.sku] = product

    def add_customer(self, customer: Customer) -> None:
        if customer.customer_id in self.customers:
            raise ValidationError(f"ID pelanggan '{customer.customer_id}' sudah terdaftar.")
        self.customers[customer.customer_id] = customer

    def get_product(self, sku: str) -> Product:
        try:
            return self.products[sku]
        except KeyError:
            raise EntityNotFoundError("Produk", sku) from None

    def get_customer(self, customer_id: str) -> Customer:
        try:
            return self.customers[customer_id]
        except KeyError:
            raise EntityNotFoundError("Pelanggan", customer_id) from None

    def _next_order_id(self) -> str:
        return f"ORD-{len(self.orders) + 1:04d}"

    # --- Alur transaksi utama ---
    def place_order(
        self,
        customer_id: str,
        items: list[tuple[str, int]],
        gateway: PaymentGateway,
    ) -> Order:
        """Buat pesanan: validasi -> kurangi stok -> bayar.

        Jika terjadi kesalahan di tengah proses, stok yang sudah dikurangi
        dikembalikan (rollback) sehingga data tetap konsisten.
        """
        reserved: list[tuple[Product, int]] = []
        order: Order | None = None
        try:
            if not items:
                raise ValidationError("Pesanan harus berisi minimal satu barang.")
            customer = self.get_customer(customer_id)
            order = Order(self._next_order_id(), customer)
            for sku, quantity in items:
                product = self.get_product(sku)
                product.reduce_stock(quantity)  # bisa memicu InsufficientStockError
                reserved.append((product, quantity))
                order.add_item(product, quantity)
            gateway.process_payment(order.total)  # bisa memicu PaymentFailedError
        except ECommerceError as exc:  # termasuk InsufficientStock & PaymentFailed
            for product, quantity in reserved:
                product.restore_stock(quantity)
            if order is not None:
                order.status = Order.STATUS_FAILED
                order.payment_method = gateway.method_name
                self.orders[order.order_id] = order
            self.audit_log.append(f"GAGAL {order.order_id if order else '-'}: {exc}")
            raise
        else:
            order.status = Order.STATUS_PAID
            order.payment_method = gateway.method_name
            self.orders[order.order_id] = order
            self.audit_log.append(f"SUKSES {order.order_id}: total Rp{order.total:,.0f}")
            return order
        finally:
            self.audit_log.append(
                f"Selesai memproses pesanan pelanggan {customer_id} "
                f"({len(reserved)} item direservasi)."
            )

    # --- Persistensi ---
    def to_dict(self) -> dict[str, Any]:
        return {
            "products": [p.to_dict() for p in self.products.values()],
            "customers": [c.to_dict() for c in self.customers.values()],
            "orders": [o.to_dict() for o in self.orders.values()],
        }

    def save(self, storage: JsonStorage) -> None:
        storage.save(self.to_dict())

    @classmethod
    def load(cls, storage: JsonStorage) -> OrderService:
        data = storage.load()
        service = cls()
        try:
            for raw in data.get("products", []):
                service.add_product(Product.from_dict(raw))
            for raw in data.get("customers", []):
                service.add_customer(Customer.from_dict(raw))
            for raw in data.get("orders", []):
                order = Order.from_dict(raw, service.customers, service.products)
                service.orders[order.order_id] = order
        except KeyError as exc:
            raise PersistenceError(f"Field wajib hilang pada data: {exc}") from exc
        return service
