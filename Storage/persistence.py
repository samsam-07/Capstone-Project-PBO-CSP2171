"""Pembaca/penyimpan status aplikasi ke berkas JSON."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from exceptions.custom_exceptions import PersistenceError


class JsonStorage:
    """Menyimpan dan memuat dict ke berkas JSON memakai pathlib.Path."""

    def __init__(self, file_path: str | Path) -> None:
        self.file_path: Path = Path(file_path)

    def exists(self) -> bool:
        return self.file_path.is_file()

    def save(self, data: dict[str, Any]) -> None:
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self.file_path.with_suffix(".tmp")
            tmp_path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            tmp_path.replace(self.file_path)  # tulis atomik agar berkas tidak rusak
        except (OSError, TypeError) as exc:
            raise PersistenceError(f"Gagal menyimpan ke {self.file_path}: {exc}") from exc

    def load(self) -> dict[str, Any]:
        try:
            raw = self.file_path.read_text(encoding="utf-8")
            data = json.loads(raw)
        except FileNotFoundError as exc:
            raise PersistenceError(f"Berkas {self.file_path} tidak ditemukan.") from exc
        except json.JSONDecodeError as exc:
            raise PersistenceError(f"Isi {self.file_path} bukan JSON valid: {exc}") from exc
        except OSError as exc:
            raise PersistenceError(f"Gagal membaca {self.file_path}: {exc}") from exc
        if not isinstance(data, dict):
            raise PersistenceError("Struktur JSON root harus berupa objek.")
        return data
