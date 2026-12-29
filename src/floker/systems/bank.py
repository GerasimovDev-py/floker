"""Сохранение профиля игрока на диск: общий банк, выбранная сложность и настройки."""

import json
import os
import tempfile
from pathlib import Path

from ..constants import DIFFICULTIES, HEIGHT, RESOLUTIONS, WIDTH


class BankStorage:
    """Хранит профиль игрока в одном JSON-файле, не затирая соседние разделы при записи.

    Имя класса сохранено для совместимости с существующим кодом банка.
    """

    def __init__(self, path: Path | None = None) -> None:
        if path is None:
            path = Path(__file__).resolve().parents[2] / "floker_save.json"
        self.path = path
        self.bank = 0
        self._data: dict = {}
        self.load()

    def load(self) -> int:
        """Читает JSON с диска. Повреждённые отдельные поля заменяются безопасными значениями."""
        data: dict = {}
        try:
            if self.path.exists():
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    data = raw
        except (OSError, ValueError, TypeError):
            data = {}

        try:
            self.bank = max(0, int(data.get("bank", 0)))
        except (ValueError, TypeError):
            self.bank = 0
        data["bank"] = self.bank

        # Нормализуем известные поля, но сохраняем неизвестные поля для совместимости будущих версий
        difficulty = data.get("difficulty")
        if difficulty not in DIFFICULTIES:
            data.pop("difficulty", None)

        raw_settings = data.get("settings")
        raw_settings = raw_settings if isinstance(raw_settings, dict) else {}
        data["settings"] = self._clean_settings(raw_settings)
        self._data = data
        return self.bank

    @staticmethod
    def _clean_settings(raw: dict) -> dict[str, int]:
        default_res = RESOLUTIONS.index((WIDTH, HEIGHT)) if (WIDTH, HEIGHT) in RESOLUTIONS else 0
        defaults: dict[str, int] = {
            "resolution_index": default_res,
            "sfx_volume": 70,
            "music_volume": 50,
        }
        cleaned: dict[str, int] = {}
        for key, default in defaults.items():
            value = raw.get(key, default)
            try:
                ivalue = int(value)
            except (ValueError, TypeError):
                cleaned[key] = default
                continue
            if key == "resolution_index":
                cleaned[key] = ivalue if 0 <= ivalue < len(RESOLUTIONS) else default
            else:
                cleaned[key] = max(0, min(100, ivalue))
        return cleaned

    def get_difficulty(self) -> str | None:
        """Возвращает сохранённую сложность или None, если игрок её ещё ни разу не выбирал."""
        value = self._data.get("difficulty")
        return value if value in DIFFICULTIES else None

    def set_difficulty(self, difficulty: str) -> bool:
        if difficulty not in DIFFICULTIES:
            return False
        self._data["difficulty"] = difficulty
        self.save()
        return True

    def get_settings(self) -> dict[str, int]:
        return self._clean_settings(self._data.get("settings", {}))

    def update_settings(
        self,
        *,
        resolution_index: int | None = None,
        sfx_volume: int | None = None,
        music_volume: int | None = None,
    ) -> None:
        """Обновляет переданные настройки и сохраняет профиль вместе с банком и сложностью."""
        merged = self.get_settings()
        updates = {
            "resolution_index": resolution_index,
            "sfx_volume": sfx_volume,
            "music_volume": music_volume,
        }
        merged.update({k: v for k, v in updates.items() if v is not None})
        self._data["settings"] = self._clean_settings(merged)
        self.save()

    def deposit(self, amount: int) -> int:
        amount = max(0, int(amount))
        self.bank += amount
        self.save()
        return self.bank

    def save(self) -> None:
        """Атомарно записывает весь профиль (банк + сложность + настройки + неизвестные поля)."""
        self._data["bank"] = max(0, int(self.bank))
        tmp_name: str | None = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=str(self.path.parent),
                prefix=f"{self.path.name}.", suffix=".tmp", delete=False,
            ) as tmp:
                json.dump(self._data, tmp, ensure_ascii=False, indent=2)
                tmp_name = tmp.name
            os.replace(tmp_name, self.path)
        except OSError:
            pass
        finally:
            if tmp_name and os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
