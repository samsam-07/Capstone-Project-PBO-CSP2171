"""Entry point: E-Commerce Inventory & Order Processing System.

Jalankan:
    python main.py          # menu interaktif
    python main.py --demo   # demo otomatis (termasuk simulasi eksepsi)
"""

from __future__ import annotations

import sys
from pathlib import Path

from exceptions.custom_exceptions import (
    ECommerceError,
    InsufficientStockError,
    InvalidPriceError,
    InvalidStockError,
    PaymentFailedError,
    PersistenceError,
)
from models.base import PaymentGateway
from models.domain import CreditCardPayment, Customer, EWalletPayment, Product
from models.services import OrderService
from storage.persistence import JsonStorage

DATA_FILE: Path = Path(__file__).resolve().parent / "data" / "app_data.json"


def seed_service() -> OrderService:
    """Isi data awal jika berkas penyimpanan belum ada."""
    service = OrderService()
    service.add_product(Product("P001", "Laptop Aspire 5", 8_500_000, 10))
    service.add_product(Product("P002", "Mouse Wireless", 150_000, 50))
    service.add_product(Product("P003", "Keyboard Mekanik", 750_000, 20))
    service.add_product(
        Product.create_discounted_product("P004", "Headset Gaming", 600_000, 15, 25)
    )
    service.add_customer(Customer("C001", "Andi Pratama", "andi@example.com"))
    service.add_customer(Customer("C002", "Sari Lumempouw", "sari@example.com"))
    return service


def load_service(storage: JsonStorage) -> OrderService:
    """Muat data; jika gagal, kembali ke data awal tanpa menghentikan aplikasi."""
    if not storage.exists():
        print("Berkas data belum ada, memakai data awal.")
        return seed_service()
    try:
        service = OrderService.load(storage)
    except PersistenceError as exc:
        print(f"[PERINGATAN] {exc}\nMemakai data awal.")
        return seed_service()
    else:
        print(f"Data dimuat dari {storage.file_path.name}.")
        return service


def show_products(service: OrderService) -> None:
    print("\n=== Daftar Produk ===")
    for product in service.products.values():
        print(" ", product)


def show_orders(service: OrderService) -> None:
    print("\n=== Daftar Pesanan ===")
    if not service.orders:
        print("  (belum ada pesanan)")
    for order in service.orders.values():
        print(
            f"  {order.order_id} | {order.customer.name} | {order.status} | "
            f"{order.payment_method or '-'} | Rp{order.total:,.0f}"
        )
        for item in order.items:
            print(f"      - {item.product.name} x{item.quantity} = Rp{item.subtotal:,.0f}")


def show_customers(service: OrderService) -> None:
    print("\n=== Daftar Pelanggan ===")
    for customer in service.customers.values():
        print(f"  {customer.customer_id} | {customer.name} | {customer.email}")


def next_customer_id(service: OrderService) -> str:
    """Hasilkan ID berikutnya (C003, C004, ...) yang belum terpakai."""
    number = len(service.customers) + 1
    while f"C{number:03d}" in service.customers:
        number += 1
    return f"C{number:03d}"


def add_customer_interactive(service: OrderService) -> None:
    """Tambah pelanggan dari masukan pengguna; kesalahan ditampilkan, bukan crash."""
    suggested = next_customer_id(service)
    customer_id = input(f"ID pelanggan [{suggested}]: ").strip() or suggested
    name = input("Nama lengkap: ")
    email = input("Email: ").strip()
    try:
        customer = Customer(customer_id, name, email)
        service.add_customer(customer)
    except ECommerceError as exc:
        print(f"  [ERROR] {exc}")
    else:
        print(f"  Pelanggan {customer.customer_id} ({customer.name}) ditambahkan.")
    finally:
        print("  (proses tambah pelanggan selesai)")


def build_gateway(choice: str, holder: str) -> PaymentGateway:
    """Polimorfisme: kedua gateway diperlakukan sebagai PaymentGateway."""
    if choice == "1":
        return CreditCardPayment(holder, "4111111111111111", 20_000_000)
    return EWalletPayment(holder, "081234567890", 5_000_000)


def attempt_order(
    service: OrderService,
    customer_id: str,
    items: list[tuple[str, int]],
    gateway: PaymentGateway,
) -> None:
    """Jalankan satu pesanan dengan penanganan eksepsi terpadu."""
    try:
        order = service.place_order(customer_id, items, gateway)
    except InsufficientStockError as exc:
        print(f"  [STOK] {exc}")
    except PaymentFailedError as exc:
        print(f"  [PEMBAYARAN] {exc}")
    except ECommerceError as exc:
        print(f"  [ERROR] {exc}")
    else:
        print(
            f"  Pesanan {order.order_id} berhasil. Subtotal Rp{order.subtotal:,.0f} + "
            f"pajak Rp{order.tax:,.0f} = Rp{order.total:,.0f}"
        )
    finally:
        print("  (proses pesanan selesai)")


def run_demo(service: OrderService, storage: JsonStorage) -> None:
    print("\n##### DEMO #####")
    show_products(service)

    print("\n1) Pesanan normal (EWallet):")
    attempt_order(service, "C001", [("P002", 2), ("P003", 1)],
                  EWalletPayment("Andi Pratama", "0812", 5_000_000))

    print("\n2) Stok tidak cukup (InsufficientStockError):")
    attempt_order(service, "C001", [("P002", 1), ("P001", 999)],
                  EWalletPayment("Andi Pratama", "0812", 5_000_000))

    print("\n3) Saldo kurang (PaymentFailedError) -> stok di-rollback:")
    before = service.get_product("P001").stock
    attempt_order(service, "C002", [("P001", 1)],
                  EWalletPayment("Sari", "0813", 1_000_000))
    print(f"  Stok P001 sebelum={before}, sesudah={service.get_product('P001').stock}")

    print("\n4) Pelanggan tidak dikenal (EntityNotFoundError):")
    attempt_order(service, "C999", [("P002", 1)],
                  EWalletPayment("?", "0", 1_000_000))

    print("\n5) Kartu kredit:")
    attempt_order(service, "C002", [("P001", 1)],
                  CreditCardPayment("Sari", "4111111111111111", 20_000_000))

    print("\n6) Validasi enkapsulasi (setter):")
    product = service.get_product("P002")
    for attr, value in (("price", -5), ("stock", -1)):
        try:
            setattr(product, attr, value)
        except (InvalidPriceError, InvalidStockError) as exc:
            print(f"  Ditolak: {exc}")

    show_orders(service)
    service.save(storage)
    print(f"\nData disimpan ke {storage.file_path}")


def prompt_int(label: str) -> int | None:
    raw = input(label).strip()
    try:
        return int(raw)
    except ValueError:
        print("  Masukan harus bilangan bulat.")
        return None


def run_menu(service: OrderService, storage: JsonStorage) -> None:
    menu = (
        "\n=== MENU ===\n1. Lihat produk\n2. Buat pesanan\n3. Lihat pesanan\n"
        "4. Tambah produk\n5. Simpan\n6. Lihat pelanggan\n7. Tambah pelanggan\n"
        "0. Simpan & keluar\nPilih: "
    )
    while True:
        choice = input(menu).strip()
        if choice == "1":
            show_products(service)
        elif choice == "2":
            customer_id = input("ID pelanggan (lihat menu 6): ").strip()
            sku = input("SKU produk: ").strip()
            quantity = prompt_int("Jumlah: ")
            if quantity is None:
                continue
            pay = input("Pembayaran (1=Kartu Kredit, 2=E-Wallet): ").strip()
            holder = service.customers[customer_id].name if customer_id in service.customers else "?"
            attempt_order(service, customer_id, [(sku, quantity)], build_gateway(pay, holder))
        elif choice == "3":
            show_orders(service)
        elif choice == "4":
            sku = input("SKU baru: ").strip()
            name = input("Nama: ").strip()
            try:
                price = float(input("Harga: "))
                stock = int(input("Stok: "))
                service.add_product(Product(sku, name, price, stock))
            except ValueError:
                print("  Harga/stok harus berupa angka.")
            except ECommerceError as exc:
                print(f"  [ERROR] {exc}")
            else:
                print("  Produk ditambahkan.")
        elif choice == "6":
            show_customers(service)
        elif choice == "7":
            add_customer_interactive(service)
        elif choice in ("5", "0"):
            try:
                service.save(storage)
            except PersistenceError as exc:
                print(f"  [ERROR] {exc}")
            else:
                print("  Data tersimpan.")
            if choice == "0":
                break
        else:
            print("  Pilihan tidak dikenal.")


def main() -> None:
    storage = JsonStorage(DATA_FILE)
    service = load_service(storage)
    if "--demo" in sys.argv:
        run_demo(service, storage)
    else:
        try:
            run_menu(service, storage)
        except (KeyboardInterrupt, EOFError):
            print("\nKeluar.")


if __name__ == "__main__":
    main()
