"""Стеклянный sci-fi HUD: кредиты, HP корабля, волна, иконки предметов с подсказками."""

import math

import pygame

from ..constants import MAX_TURRETS, WEAPON_NAMES
from ..systems.waves import WaveManager
from .fonts import draw_text
from .icons import draw_coin, draw_item_icon
from .theme import CATEGORY_COLORS, draw_panel

_STAT_BADGES = [
    ("fire_rate", lambda b: b.levels.get("fire_rate", 0)),
    ("spread", lambda b: b.projectile_count),
    ("damage", lambda b: b.levels.get("damage", 0)),
    ("move_speed", lambda b: b.levels.get("move_speed", 0)),
    ("bullet_speed", lambda b: b.levels.get("bullet_speed", 0)),
    ("base_hp", lambda b: b.levels.get("base_hp", 0)),
    ("turret", lambda b: b.levels.get("turret", 0)),
]

_TOOLTIP_NAMES = {
    "cannon": "Тяжёлая пушка",
    "minigun": "Пулемёт",
    "rocket": "Ракетница",
    "fire_rate": "Модуль скорострельности",
    "spread": "Ширина залпа (снарядов в выстреле)",
    "damage": "Модуль урона",
    "move_speed": "Двигатели скорости",
    "bullet_speed": "Ускоритель снарядов",
    "base_hp": "Броня базы",
    "turret": "Турели на базе",
}


class Hud:
    def __init__(self) -> None:
        self._item_tiles: list[tuple[pygame.Rect, str, str]] = []

    def _items_info(self, build, turret_count: int) -> list[tuple[str, int, str]]:
        """Собирает список (иконка, значок-число, подпись) для правого верхнего панно."""
        items: list[tuple[str, int, str]] = [(build.weapon, build.projectile_count, f"{WEAPON_NAMES[build.weapon]} (снарядов: {build.projectile_count})")]
        for key, getter in _STAT_BADGES:
            val = getter(build)
            if key == "turret":
                val = turret_count
            if val > 0 and not (key == "spread" and val <= 1):
                items.append((key, val, f"{_TOOLTIP_NAMES[key]}: {val}"))
        return items

    def draw(
        self,
        surface: pygame.Surface,
        credits: int,
        build,
        turret_count: int,
        stacks: int,
        waves: WaveManager,
        now: int,
        player_hp: int = 100,
        player_max_hp: int = 100,
    ) -> None:
        w, h = surface.get_size()

        # === ЛЕВАЯ ПАНЕЛЬ СОСТОЯНИЯ ===
        left_panel = pygame.Rect(14, 14, 292, 148)
        draw_panel(surface, left_panel, accent=(80, 150, 235), alpha=224, radius=14)

        draw_coin(surface, (left_panel.left + 26, left_panel.top + 25), 11)
        draw_text(surface, f"{credits}", (left_panel.left + 44, left_panel.top + 25), 26, (255, 215, 95), bold=True, anchor="midleft")
        draw_text(surface, "кредитов", (left_panel.left + 118, left_panel.top + 26), 17, (180, 195, 225), anchor="midleft")

        # Полоска здоровья корабля
        draw_text(surface, "КОРАБЛЬ", (left_panel.left + 16, left_panel.top + 48), 15, (170, 200, 240), bold=True, anchor="midleft")
        hp_bar = pygame.Rect(left_panel.left + 84, left_panel.top + 44, 176, 16)
        pygame.draw.rect(surface, (10, 16, 28), hp_bar, border_radius=8)
        ratio = max(0.0, min(1.0, player_hp / max(1, player_max_hp)))
        fill_w = round(hp_bar.width * ratio)
        col_hp = (80, 230, 135) if ratio > 0.5 else ((255, 205, 75) if ratio > 0.25 else (255, 95, 95))
        if fill_w > 0:
            pygame.draw.rect(surface, col_hp, pygame.Rect(hp_bar.x, hp_bar.y, fill_w, hp_bar.height), border_radius=8)
        pygame.draw.rect(surface, (140, 190, 240), hp_bar, width=1, border_radius=8)
        draw_text(surface, f"{player_hp}/{player_max_hp}", (hp_bar.centerx, hp_bar.centery), 14, (255, 255, 255), bold=True, anchor="center")

        # Оружие с иконкой
        draw_item_icon(surface, build.weapon, (left_panel.left + 28, left_panel.top + 88), 28)
        draw_text(surface, WEAPON_NAMES.get(build.weapon, build.weapon), (left_panel.left + 46, left_panel.top + 88), 19, (220, 236, 255), bold=True, anchor="midleft")

        if stacks > 0:
            draw_text(surface, f"Временный бонус стрельбы: x{stacks} стак.", (left_panel.left + 16, left_panel.top + 120), 16, (255, 190, 100), bold=True, anchor="midleft")
        else:
            draw_text(surface, f"Снарядов за выстрел: {build.projectile_count}", (left_panel.left + 16, left_panel.top + 120), 16, (165, 190, 225), anchor="midleft")

        # === ЦЕНТРАЛЬНАЯ ПАНЕЛЬ ВОЛНЫ ===
        cw_panel = min(370, max(290, int(w * 0.32)))
        center_panel = pygame.Rect(w // 2 - cw_panel // 2, 14, cw_panel, 96)
        draw_panel(surface, center_panel, accent=(95, 175, 255), alpha=222, radius=14)

        if waves.in_break:
            seconds_left = max(0, math.ceil((waves.break_ends_at - now) / 1000))
            draw_text(surface, f"Передышка перед волной {waves.wave}", (w // 2, center_panel.top + 22), 22, (255, 215, 110), bold=True, anchor="midtop")
            draw_text(surface, f"Отдых: {seconds_left} с — можно перезарядиться", (w // 2, center_panel.top + 50), 18, (150, 235, 255), bold=True, anchor="midtop")
        else:
            draw_text(surface, f"Волна {waves.wave}  •  астероидов: {waves.total}", (w // 2, center_panel.top + 18), 22, (195, 232, 255), bold=True, anchor="midtop")
            bar = pygame.Rect(center_panel.left + 24, center_panel.top + 52, center_panel.width - 48, 12)
            pygame.draw.rect(surface, (12, 20, 34), bar, border_radius=6)
            prog = waves.resolved / max(1, waves.total)
            if prog > 0:
                pygame.draw.rect(surface, (95, 195, 255), pygame.Rect(bar.x, bar.y, max(4, round(bar.width * prog)), bar.height), border_radius=6)
            pygame.draw.rect(surface, (110, 160, 220), bar, width=1, border_radius=6)
            draw_text(surface, f"{waves.resolved}/{waves.total} (убито {waves.killed})", (w // 2, bar.bottom + 4), 14, (175, 198, 228), anchor="midtop")

        # === ПРАВЫЙ ВЕРХНИЙ УГОЛ: ПАУЗА И ПАНЕЛЬ ПРЕДМЕТОВ ===
        esc_chip = pygame.Rect(w - 184, 14, 170, 34)
        draw_panel(surface, esc_chip, accent=(110, 135, 175), alpha=210, radius=17, brackets=False)
        draw_text(surface, "Esc — пауза", esc_chip.center, 17, (205, 218, 240), bold=True, anchor="center")

        items = self._items_info(build, turret_count)
        tile_size = 44
        gap = 6
        cols = min(6, max(4, min(len(items), int(w * 0.25) // (tile_size + gap))))
        rows = math.ceil(len(items) / cols)
        panel_w = cols * (tile_size + gap) - gap + 20
        panel_h = rows * (tile_size + gap) - gap + 44
        item_panel = pygame.Rect(w - panel_w - 14, 56, panel_w, panel_h)
        draw_panel(surface, item_panel, accent=(95, 170, 235), alpha=214, radius=12, brackets=False)
        draw_text(surface, "Модули и предметы", (item_panel.left + 10, item_panel.top + 7), 14, (165, 195, 235), bold=True)

        self._item_tiles.clear()
        mouse_pos = pygame.mouse.get_pos()
        hovered_tip: str | None = None
        for idx, (icon_key, count, tip) in enumerate(items):
            r_i, c_i = divmod(idx, cols)
            tx = item_panel.left + 10 + c_i * (tile_size + gap)
            ty = item_panel.top + 30 + r_i * (tile_size + gap)
            tile_rect = pygame.Rect(tx, ty, tile_size, tile_size)
            self._item_tiles.append((tile_rect, icon_key, tip))

            hovered = tile_rect.collidepoint(mouse_pos)
            if hovered:
                hovered_tip = tip
            tile_bg = (36, 56, 88) if hovered else (22, 34, 56)
            pygame.draw.rect(surface, tile_bg, tile_rect, border_radius=9)
            pygame.draw.rect(surface, CATEGORY_COLORS.get(icon_key, (95, 165, 230)), tile_rect, width=1, border_radius=9)
            draw_item_icon(surface, icon_key, tile_rect.center, 30)

            # Бейдж числа (значок стака / уровня)
            badge_c = (tile_rect.right - 4, tile_rect.bottom - 4)
            pygame.draw.circle(surface, (15, 25, 42), badge_c, 10)
            pygame.draw.circle(surface, (120, 195, 255), badge_c, 10, width=1)
            draw_text(surface, str(count), badge_c, 12, (235, 245, 255), bold=True, anchor="center", shadow=False)

        if hovered_tip:
            tip_w = max(200, min(380, len(hovered_tip) * 9 + 28))
            tip_rect = pygame.Rect(w - tip_w - 14, item_panel.bottom + 8, tip_w, 40)
            draw_panel(surface, tip_rect, accent=(120, 200, 255), alpha=245, radius=10, brackets=False)
            draw_text(surface, hovered_tip, tip_rect.center, 17, (235, 245, 255), bold=True, anchor="center")
