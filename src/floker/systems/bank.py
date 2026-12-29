"""Общий банк валюты игрока с сохранением на диск."""

import json
from pathlib import Path


class BankStorage:
    """Хранит глобальный баланс игрока (для будущих кораблей и планет)."""

    def __init__(self, path: Path | None = None) -> None:
        if path is None:
            path = Path(__file__).resolve().parents[2] / "floker_save.json"
        self.path = path
        self.bank = 0
        self.load()

    def load(self) -> int:
        try:
            if self.path.exists():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self.bank = max(0, int(data.get("bank", 0)))
        except (OSError, ValueError, TypeError):
            self.bank = 0
        return self.bank

    def deposit(self, amount: int) -> int:
        amount = max(0, int(amount))
        self.bank += amount
        self.save()
        return self.bank

    def save(self) -> None:
        try:
            self.path.write_text(json.dumps({"bank": self.bank}, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass
