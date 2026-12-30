"""Баланс мета-прогрессии игрока (XP и уровни) и улучшений Космической станции."""

from __future__ import annotations

from ..constants import (
    MAX_STATION_UPGRADE_LEVEL,
    STATION_BULLET_SPEED_PER_LVL,
    STATION_DASH_CD_REDUCTION_PER_LVL,
    STATION_DASH_RANGE_PER_LVL,
    STATION_HP_BONUS_PER_LVL,
    STATION_SPEED_MULT_PER_LVL,
)


def xp_to_next(level: int) -> int:
    """Сколько XP нужно для перехода с уровня `level` на `level + 1`.

    Кривая специально долгая: первые 2–3 уровня проходятся за первые волны (чтобы игрок почувствовал
    прогресс), но дальше стоимость быстро растёт — к 10-му уровню нужно ~2–3 полных забега на уровень,
    а 30–50-е уровни требуют уже десятков прохождений.
    """
    level = max(1, int(level))
    raw = 70.0 * level + 38.0 * (level ** 1.75)
    return int(round(raw / 5.0) * 5)


# Порядок словаря задаёт порядок карточек слева в интерфейсе станции.
STATION_UPGRADES: dict[str, dict] = {
    "ship_hp": {
        "name": "Прочность корабля",
        "desc": "Постоянно увеличивает максимальный запас здоровья корабля игрока во всех забегах. Бонус суммируется с базовым HP корабля и позволяет выдерживать больше столкновений и попаданий.",
        "icon": "st_hp",
        "req_level": 1,
        "base_cost": 120,
        "step_cost": 70,
        "player_cost": 12,
        "accent": (95, 230, 135),
    },
    "ship_speed": {
        "name": "Скорость корабля",
        "desc": "Постоянно повышает максимальную скорость движения истребителя. Проще уклоняться от астероидов, ракет и выходить из-под огня вражеских истребителей.",
        "icon": "st_speed",
        "req_level": 2,
        "base_cost": 160,
        "step_cost": 85,
        "player_cost": 14,
        "accent": (85, 195, 255),
    },
    "bullet_speed": {
        "name": "Скорость пули",
        "desc": "Постоянно увеличивает скорость полёта снарядов вашего корабля. Снаряды быстрее долетают до далёких истребителей и удобнее перехватывают ракеты.",
        "icon": "st_bullet",
        "req_level": 3,
        "base_cost": 180,
        "step_cost": 95,
        "player_cost": 16,
        "accent": (255, 205, 95),
    },
    "dash_cooldown": {
        "name": "КД дэша",
        "desc": "Уменьшает время перезарядки рывка на Shift. Рывок можно совершать чаще. Общее снижение КД ограничено -60% для баланса.",
        "icon": "st_dash_cd",
        "req_level": 5,
        "base_cost": 240,
        "step_cost": 120,
        "player_cost": 20,
        "accent": (255, 150, 95),
    },
    "dash_range": {
        "name": "Дальность дэша",
        "desc": "Увеличивает длину скачка при рывке на Shift. Позволяет перепрыгивать целые скопления астероидов и проходить сквозь стены огня врагов.",
        "icon": "st_dash_range",
        "req_level": 8,
        "base_cost": 280,
        "step_cost": 140,
        "player_cost": 24,
        "accent": (195, 135, 255),
    },
}


def station_upgrade_cost(stat_id: str, stat_level: int, player_level: int) -> int:
    """Цена следующего уровня улучшения: зависит и от прокачки стата, и от уровня игрока.

    Чем выше уровень игрока, тем больше XP/кредитов он приносит за забег — поэтому цены мягко
    масштабируются от `player_level`, оставаясь сбалансированными по отношению к доходу игрока.
    """
    info = STATION_UPGRADES[stat_id]
    stat_level = max(0, int(stat_level))
    player_level = max(1, int(player_level))
    raw = info["base_cost"] + info["step_cost"] * stat_level + info["player_cost"] * (player_level - 1)
    return int(round(raw / 5.0) * 5)


def station_effect_value(stat_id: str, level: int) -> float:
    """Численный бонус стата на заданном уровне прокачки станции (для описания и применения)."""
    if stat_id == "ship_hp":
        return STATION_HP_BONUS_PER_LVL * level
    if stat_id == "ship_speed":
        return STATION_SPEED_MULT_PER_LVL * level * 100.0
    if stat_id == "bullet_speed":
        return STATION_BULLET_SPEED_PER_LVL * level * 100.0
    if stat_id == "dash_cooldown":
        return min(0.60, STATION_DASH_CD_REDUCTION_PER_LVL * level) * 100.0
    if stat_id == "dash_range":
        return STATION_DASH_RANGE_PER_LVL * level * 100.0
    return 0.0


def station_effect_label(stat_id: str, level: int) -> str:
    """Короткая строка текущего суммарного бонуса, например «+40 HP» или «-24% КД»."""
    v = station_effect_value(stat_id, level)
    if stat_id == "ship_hp":
        return f"+{int(round(v))} HP"
    if stat_id == "ship_speed":
        return f"+{v:.0f}% скор."
    if stat_id == "bullet_speed":
        return f"+{v:.0f}% пуль"
    if stat_id == "dash_cooldown":
        return f"-{v:.0f}% КД"
    if stat_id == "dash_range":
        return f"+{v:.0f}% дальн."
    return ""


def is_station_upgrade_unlocked(stat_id: str, player_level: int) -> bool:
    return player_level >= STATION_UPGRADES[stat_id]["req_level"]


def is_station_upgrade_maxed(stat_id: str, stat_level: int) -> bool:
    return stat_level >= STATION_UPGRADES[stat_id].get("max_level", MAX_STATION_UPGRADE_LEVEL)
