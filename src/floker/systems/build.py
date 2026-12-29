"""Характеристики и постоянные улучшения текущего забега (живут до смерти игрока)."""

from ..constants import (
    BASE_MAX_HP,
    BASE_SHOOT_DELAY,
    FIRE_RATE_FACTOR,
    FIRE_RATE_UPGRADE_MULT,
    MIN_SHOOT_DELAY,
    MIN_WEAPON_DELAY,
    PLAYER_SPEED,
    ROCKET_SPLASH_RADIUS,
    WEAPON_BASE_DAMAGE,
    WEAPON_BASE_DELAY,
)


class PlayerBuild:
    """Все купленные за забег улучшения. Полностью стакаются и сбрасываются только после смерти."""

    def __init__(self) -> None:
        self.weapon = "cannon"
        self.levels: dict[str, int] = {
            "move_speed": 0,
            "bullet_speed": 0,
            "base_hp": 0,
            "damage": 0,
            "fire_rate": 0,
            "spread": 0,
            "turret": 0,
        }

    def level_of(self, key: str) -> int:
        if key == "turret":
            return self.levels.get("turret", 0)
        return self.levels.get(key, 0)

    def add_level(self, key: str, amount: int = 1) -> None:
        self.levels[key] = self.levels.get(key, 0) + amount

    @property
    def move_speed(self) -> float:
        """Скорость корабля с учётом купленных уровней."""
        return PLAYER_SPEED * (1.15 ** self.levels["move_speed"])

    @property
    def bullet_speed_mult(self) -> float:
        return 1.0 + 0.2 * self.levels["bullet_speed"]

    @property
    def projectile_count(self) -> int:
        """Количество снарядов за выстрел (расширение огня в ширину)."""
        return 1 + self.levels["spread"]

    def max_base_hp_bonus(self) -> int:
        return self.levels["base_hp"] * 25

    @property
    def base_damage(self) -> int:
        base = WEAPON_BASE_DAMAGE[self.weapon]
        bonus_per_lvl = 4 if self.weapon == "minigun" else (28 if self.weapon == "rocket" else 7)
        return base + bonus_per_lvl * self.levels["damage"]

    @property
    def splash_radius(self) -> int:
        return ROCKET_SPLASH_RADIUS + 12 * self.levels["damage"] if self.weapon == "rocket" else 0

    def shoot_delay(self, temp_buff_stacks: int = 0) -> int:
        """Общая задержка выстрела: база оружия * постоянные уровни * временные стаки."""
        weapon_delay = WEAPON_BASE_DELAY.get(self.weapon, BASE_SHOOT_DELAY)
        delay = weapon_delay * (FIRE_RATE_UPGRADE_MULT ** self.levels["fire_rate"])
        delay *= FIRE_RATE_FACTOR ** temp_buff_stacks
        floor = max(MIN_SHOOT_DELAY, MIN_WEAPON_DELAY)
        return max(floor, round(delay))
