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
    # === Дорогие улучшения активных способностей (вкладка «Способности») ===
    "swarm_cd": {
        "name": "РОЙ: перезарядка",
        "desc": "Дорогое улучшение активной способности «РОЙ». Постоянно уменьшает время перезарядки роя во всех уровнях.",
        "icon": "fire_rate",
        "req_level": 2,
        "base_cost": 700,
        "step_cost": 550,
        "player_cost": 40,
        "max_level": 5,
        "accent": (255, 172, 75),
    },
    "swarm_damage": {
        "name": "РОЙ: урон ракет",
        "desc": "Дорогое улучшение «РОЙ». Увеличивает урон каждой маленькой ракеты роя на +15% за уровень.",
        "icon": "rocket",
        "req_level": 3,
        "base_cost": 750,
        "step_cost": 600,
        "player_cost": 40,
        "max_level": 5,
        "accent": (255, 172, 75),
    },
    "shield_dur": {
        "name": "Щит: длительность",
        "desc": "Дорогое улучшение «Энергетический щит». Увеличивает время действия щита на корабле и базе на +1 с за уровень.",
        "icon": "st_hp",
        "req_level": 3,
        "base_cost": 800,
        "step_cost": 650,
        "player_cost": 45,
        "max_level": 4,
        "accent": (198, 115, 255),
    },
    "shield_cd": {
        "name": "Щит: перезарядка",
        "desc": "Дорогое улучшение «Энергетический щит». Уменьшает перезарядку энергетического щита на 8% за уровень.",
        "icon": "fire_rate",
        "req_level": 2,
        "base_cost": 700,
        "step_cost": 550,
        "player_cost": 40,
        "max_level": 5,
        "accent": (198, 115, 255),
    },
    "striker_cd": {
        "name": "Штурмовик: перезарядка",
        "desc": "Дорогое улучшение «Помощь штурмовика». Уменьшает перезарядку вызова штурмовиков на 8% за уровень.",
        "icon": "fire_rate",
        "req_level": 2,
        "base_cost": 650,
        "step_cost": 520,
        "player_cost": 40,
        "max_level": 5,
        "accent": (90, 195, 255),
    },
    "striker_count": {
        "name": "Штурмовик: количество",
        "desc": "Дорогое улучшение «Помощь штурмовика». Призывает дополнительных штурмовиков: уже 1-й уровень призывает двух штурмовиков, которые атакуют разные цели.",
        "icon": "squad",
        "req_level": 5,
        "base_cost": 1200,
        "step_cost": 1000,
        "player_cost": 50,
        "max_level": 3,
        "accent": (90, 195, 255),
    },
    "striker_damage": {
        "name": "Штурмовик: урон",
        "desc": "Дорогое улучшение «Помощь штурмовика». Увеличивает урон синих снарядов турели штурмовика на +20% за уровень.",
        "icon": "damage",
        "req_level": 3,
        "base_cost": 700,
        "step_cost": 550,
        "player_cost": 40,
        "max_level": 5,
        "accent": (90, 195, 255),
    },
}

BASE_STATION_STATS: tuple[str, ...] = ("ship_hp", "ship_speed", "bullet_speed", "dash_cooldown", "dash_range")
ABILITY_STATION_STATS: tuple[str, ...] = (
    "swarm_cd", "swarm_damage", "shield_dur", "shield_cd", "striker_cd", "striker_count", "striker_damage",
)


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
    if stat_id in ("swarm_cd", "shield_cd"):
        return -8.0 * level
    if stat_id == "striker_cd":
        return -8.0 * level
    if stat_id == "swarm_damage":
        return 15.0 * level
    if stat_id == "striker_damage":
        return 20.0 * level
    if stat_id == "shield_dur":
        return float(level)
    if stat_id == "striker_count":
        return 1.0 + level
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
    if stat_id in ("swarm_cd", "shield_cd", "striker_cd"):
        return f"{int(round(v))}% КД"
    if stat_id in ("swarm_damage", "striker_damage"):
        return f"+{int(round(v))}% ур."
    if stat_id == "shield_dur":
        return f"+{int(round(v))} с щита"
    if stat_id == "striker_count":
        return f"{int(round(v))} штурм."
    return ""


def is_station_upgrade_unlocked(stat_id: str, player_level: int) -> bool:
    return player_level >= STATION_UPGRADES[stat_id]["req_level"]


def is_station_upgrade_maxed(stat_id: str, stat_level: int) -> bool:
    return stat_level >= STATION_UPGRADES[stat_id].get("max_level", MAX_STATION_UPGRADE_LEVEL)
