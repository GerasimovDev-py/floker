"""Сохранение профиля игрока на диск: общий банк, выбранная сложность и настройки."""

import json
import os
import tempfile
from pathlib import Path

import pygame

from ..constants import DIFFICULTIES, HEIGHT, MAX_STATION_UPGRADE_LEVEL, RESOLUTIONS, TOTAL_LEVELS, WIDTH
from ..paths import default_save_path
from .keybinds import clean_keybinds
from .progression import STATION_UPGRADES, is_station_upgrade_unlocked, station_upgrade_cost, xp_to_next


class BankStorage:
    """Хранит профиль игрока в одном JSON-файле, не затирая соседние разделы при записи.

    Имя класса сохранено для совместимости с существующим кодом банка.
    """

    def __init__(self, path: Path | None = None) -> None:
        if path is None:
            path = default_save_path()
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

        # Открытые планеты (1-я открыта всегда, остальные открываются за прохождение предыдущих)
        unlocked: set[int] = {1}
        raw_unlocked = data.get("unlocked_levels", [1])
        if isinstance(raw_unlocked, (list, tuple, set)):
            for item in raw_unlocked:
                try:
                    lv = int(item)
                except (ValueError, TypeError):
                    continue
                if 1 <= lv <= TOTAL_LEVELS:
                    unlocked.add(lv)
        data["unlocked_levels"] = sorted(unlocked)

        # Пройденные планеты (для метки «Пройдено» без пульсации)
        completed: set[int] = set()
        raw_completed = data.get("completed_levels", [])
        if isinstance(raw_completed, (list, tuple, set)):
            for item in raw_completed:
                try:
                    lv = int(item)
                except (ValueError, TypeError):
                    continue
                if 1 <= lv <= TOTAL_LEVELS:
                    completed.add(lv)
        data["completed_levels"] = sorted(completed)

        # Уровень и опыт игрока (мета-прогрессия)
        try:
            pl_level = max(1, int(data.get("player_level", 1)))
        except (ValueError, TypeError):
            pl_level = 1
        try:
            xp_val = max(0, int(data.get("xp", 0)))
        except (ValueError, TypeError):
            xp_val = 0
        data["player_level"] = pl_level
        data["xp"] = xp_val

        # Уровни улучшений Космической станции
        raw_stats = data.get("stat_levels", {})
        raw_stats = raw_stats if isinstance(raw_stats, dict) else {}
        cleaned_stats: dict[str, int] = {}
        for key in STATION_UPGRADES:
            try:
                sl = int(raw_stats.get(key, 0))
            except (ValueError, TypeError):
                sl = 0
            cleaned_stats[key] = max(0, min(MAX_STATION_UPGRADE_LEVEL, sl))
        data["stat_levels"] = cleaned_stats

        # Пользовательские назначения клавиш (Назначение клавиш)
        data["keybinds"] = clean_keybinds(data.get("keybinds"))

        self._xp_last_save_ms = 0
        self._data = data
        return self.bank

    @staticmethod
    def _clean_settings(raw: dict) -> dict:
        default_res = RESOLUTIONS.index((WIDTH, HEIGHT)) if (WIDTH, HEIGHT) in RESOLUTIONS else 0
        defaults: dict = {
            "resolution_index": default_res,
            "sfx_volume": 70,
            "music_volume": 50,
            "fullscreen": False,
        }
        cleaned: dict = {}
        for key, default in defaults.items():
            value = raw.get(key, default)
            if key == "fullscreen":
                if isinstance(value, str):
                    cleaned[key] = value.strip().lower() in ("1", "true", "yes", "on")
                else:
                    cleaned[key] = bool(value)
                continue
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

    def get_unlocked_levels(self) -> set[int]:
        """Возвращает множество номеров открытых уровней-планет."""
        raw = self._data.get("unlocked_levels", [1])
        return {int(v) for v in raw if isinstance(v, int) and 1 <= v <= TOTAL_LEVELS} or {1}

    def unlock_level(self, level: int) -> bool:
        """Открывает уровень и сохраняет профиль на диск. Возвращает False при неверном номере."""
        try:
            lv = int(level)
        except (ValueError, TypeError):
            return False
        if not (1 <= lv <= TOTAL_LEVELS):
            return False
        levels = self.get_unlocked_levels()
        levels.add(lv)
        self._data["unlocked_levels"] = sorted(levels)
        self.save()
        return True

    def get_completed_levels(self) -> set[int]:
        raw = self._data.get("completed_levels", [])
        return {int(v) for v in raw if isinstance(v, int) and 1 <= v <= TOTAL_LEVELS}

    def mark_level_completed(self, level: int) -> bool:
        try:
            lv = int(level)
        except (ValueError, TypeError):
            return False
        if not (1 <= lv <= TOTAL_LEVELS):
            return False
        levels = self.get_completed_levels()
        levels.add(lv)
        self._data["completed_levels"] = sorted(levels)
        self.save()
        return True

    # ---------- Уровень игрока и опыт ----------

    def get_player_level(self) -> int:
        return max(1, int(self._data.get("player_level", 1)))

    def get_xp(self) -> int:
        return max(0, int(self._data.get("xp", 0)))

    def add_xp(self, amount: int) -> list[int]:
        """Добавляет опыт; возвращает список новых достигнутых уровней (например [2] или [3, 4]).

        При повышении уровня сохраняет профиль сразу; при обычном начислении сбрасывает на диск
        не чаще одного раза в 2 секунды, чтобы не нагружать файловую систему на каждом астероиде.
        """
        try:
            amount = int(amount)
        except (ValueError, TypeError):
            return []
        if amount <= 0:
            return []
        level = self.get_player_level()
        xp = self.get_xp() + amount
        gained: list[int] = []
        while xp >= xp_to_next(level):
            xp -= xp_to_next(level)
            level += 1
            gained.append(level)
        self._data["player_level"] = level
        self._data["xp"] = xp

        now_ms = pygame.time.get_ticks() if pygame.get_init() else 0
        if gained or now_ms - getattr(self, "_xp_last_save_ms", 0) >= 2000:
            self._xp_last_save_ms = now_ms
            self.save()
        return gained

    # ---------- Улучшения Космической станции ----------

    def get_keybinds(self) -> dict[str, list[int]]:
        return {a: list(keys) for a, keys in clean_keybinds(self._data.get("keybinds")).items()}

    def save_keybinds(self, mapping: dict[str, list[int]]) -> None:
        """Сохраняет назначения клавиш в профиль с валидацией значений."""
        self._data["keybinds"] = clean_keybinds(mapping)
        self.save()

    def get_stat_levels(self) -> dict[str, int]:
        raw = self._data.get("stat_levels", {})
        return {key: int(raw.get(key, 0)) for key in STATION_UPGRADES}

    def get_stat_level(self, stat_id: str) -> int:
        return int(self.get_stat_levels().get(stat_id, 0))

    def buy_station_upgrade(self, stat_id: str) -> tuple[str, int]:
        """Покупает уровень улучшения станции. Возвращает (статус, цена).

        Статусы: "ok", "unknown", "locked" (низкий уровень игрока), "max", "poor" (мало кредитов).
        """
        if stat_id not in STATION_UPGRADES:
            return "unknown", 0
        stat_lvl = self.get_stat_level(stat_id)
        player_lvl = self.get_player_level()
        cost = station_upgrade_cost(stat_id, stat_lvl, player_lvl)
        if not is_station_upgrade_unlocked(stat_id, player_lvl):
            return "locked", cost
        max_lvl = STATION_UPGRADES[stat_id].get("max_level", MAX_STATION_UPGRADE_LEVEL)
        if stat_lvl >= max_lvl:
            return "max", cost
        if self.bank < cost:
            return "poor", cost
        self.bank -= cost
        stats = self.get_stat_levels()
        stats[stat_id] = stat_lvl + 1
        self._data["stat_levels"] = stats
        self.save()
        return "ok", cost

    def get_settings(self) -> dict:
        return self._clean_settings(self._data.get("settings", {}))

    def update_settings(
        self,
        *,
        resolution_index: int | None = None,
        sfx_volume: int | None = None,
        music_volume: int | None = None,
        fullscreen: bool | None = None,
    ) -> None:
        """Обновляет переданные настройки и сохраняет профиль вместе с банком и сложностью."""
        merged = self.get_settings()
        updates = {
            "resolution_index": resolution_index,
            "sfx_volume": sfx_volume,
            "music_volume": music_volume,
            "fullscreen": fullscreen,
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
