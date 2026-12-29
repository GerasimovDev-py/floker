"""Определения постоянных улучшений и генерация трёх карточек в магазине между волнами."""

import random

from ..constants import (
    BASE_HP_UPGRADE_AMOUNT,
    BASE_REPAIR_FRACTION,
    MAX_SQUAD_SOLDIERS,
    MAX_TURRETS,
    UPGRADE_PRICES,
    WEAPON_CARD_PRICES,
    WEAPON_NAMES,
)
from .build import PlayerBuild

UPGRADE_INFO: dict[str, tuple[str, str]] = {
    "base_hp": ("Прочность базы", f"+{BASE_HP_UPGRADE_AMOUNT} к максимальному HP базы и мгновенное лечение на +{BASE_HP_UPGRADE_AMOUNT} HP."),
    "move_speed": ("Скорость корабля", "+15% к скорости передвижения корабля навсегда."),
    "bullet_speed": ("Скорость снарядов", "+20% к скорости полёта всех снарядов навсегда."),
    "fire_rate": ("Скорострельность", "-15% к задержке выстрела. Стакается многократно!"),
    "damage": ("Мощность урона", "Увеличивает урон снарядов и силу взрыва ракет."),
    "spread": ("Ширина залпа", "+1 снаряд за выстрел в ширину — огонь накрывает большую площадь."),
    "turret": ("Тяжёлая турель", "Всегда надёжно сбивает астероиды в зоне досягаемости. По вражеским кораблям попадает с шансом 50%."),
    "squad": ("Оперативная группа", "+1 боец на фундаменте базы. Часто стреляет боевыми автоматами и сбивает астероиды."),
    "repair": ("Ремонт базы", f"Мгновенно восстанавливает {int(BASE_REPAIR_FRACTION * 100)}% максимального HP базы."),
    "minigun": ("Оружие: Пулемёт", "Очень высокая скорострельность. Остаётся с вами до конца уровня."),
    "rocket": ("Оружие: Ракетница", "Мощный урон и сплеш. Закрепляется и остаётся с вами до конца уровня."),
}


def get_upgrade_cost(upgrade_id: str, build: PlayerBuild) -> int:
    if upgrade_id in WEAPON_CARD_PRICES:
        return WEAPON_CARD_PRICES[upgrade_id]
    base, step = UPGRADE_PRICES[upgrade_id]
    lvl = build.levels.get("turret", 0) if upgrade_id == "turret" else build.levels.get(upgrade_id, 0)
    return base + step * lvl


def is_upgrade_available(upgrade_id: str, build: PlayerBuild, allow_repair: bool = True) -> bool:
    if upgrade_id == "repair":
        return allow_repair  # ремонт предлагается только на повреждённой базе
    if upgrade_id == "turret":
        return build.levels.get("turret", 0) < MAX_TURRETS
    if upgrade_id == "squad":
        return build.levels.get("squad", 0) < MAX_SQUAD_SOLDIERS
    if upgrade_id in WEAPON_CARD_PRICES:
        # До выбора специального оружия можно предложить любую пушку. После выбора
        # чужие типы оружия больше никогда не попадают в карты наград или реролл.
        return not build.weapon_chosen and build.weapon == "cannon"
    return True


def roll_upgrades(
    build: PlayerBuild,
    count: int = 3,
    rng: random.Random | None = None,
    *,
    allow_repair: bool = True,
) -> list[str]:
    """Выбирает `count` разных доступных улучшений. Ремонт исключается на полной базе."""
    rng = rng or random
    available = [key for key in UPGRADE_INFO if is_upgrade_available(key, build, allow_repair=allow_repair)]
    rng.shuffle(available)
    return available[:count]


def upgrade_label(upgrade_id: str) -> str:
    return UPGRADE_INFO[upgrade_id][0]


def upgrade_description(upgrade_id: str, build: PlayerBuild) -> str:
    title_desc = UPGRADE_INFO[upgrade_id][1]
    if upgrade_id in WEAPON_CARD_PRICES:
        return title_desc
    lvl = build.levels.get(upgrade_id, 0)
    return f"{title_desc}\n\nСейчас уровень: {lvl}"


def reroll_upgrades(
    build: PlayerBuild,
    previous: list[str],
    count: int = 3,
    rng: random.Random | None = None,
    *,
    allow_repair: bool = True,
) -> list[str]:
    """Выдаёт новый набор карточек, стараясь не повторять предыдущие три."""
    rng = rng or random
    prev_set = set(previous)
    best = roll_upgrades(build, count, rng, allow_repair=allow_repair)
    for _ in range(15):
        if set(best) != prev_set:
            return best
        best = roll_upgrades(build, count, rng, allow_repair=allow_repair)
    return best


def weapon_display_name(build: PlayerBuild) -> str:
    return WEAPON_NAMES.get(build.weapon, build.weapon)
