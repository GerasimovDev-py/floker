"""Читаемый sci-fi HUD: кредиты, здоровье корабля, волна и компактные иконки модулей."""

import math

import pygame

from ..constants import TOTAL_WAVES, WEAPON_NAMES
from ..systems.waves import WaveManager
from .fonts import draw_text, text_width
from .icons import draw_coin, draw_item_icon
from .theme import CATEGORY_COLORS, draw_panel

_STAT_BADGES = [
    ("fire_rate", lambda b: b.levels.get("fire_rate", 0)),
    ("spread", lambda b: b.projectile_count - 1),
    ("damage", lambda b: b.levels.get("damage", 0)),
    ("move_speed", lambda b: b.levels.get("move_speed", 0)),
    ("bullet_speed", lambda b: b.levels.get("bullet_speed", 0)),
    ("base_hp", lambda b: b.levels.get("base_hp", 0)),
    ("turret", lambda b: b.levels.get("turret", 0)),
    ("squad", lambda b: b.levels.get("squad", 0)),
]

_TOOLTIP_NAMES = {
    "cannon": "Тяжёлая пушка — базовое оружие",
    "minigun": "Пулемёт — выбранное оружие",
    "rocket": "Ракетница — выбранное оружие",
    "fire_rate": "Скорострельность",
    "spread": "Ширина залпа",
    "damage": "Урон орудий",
    "move_speed": "Скорость корабля",
    "bullet_speed": "Скорость снарядов",
    "base_hp": "Прочность базы",
    "turret": "Тяжёлая турель — бьёт камни наверняка, по кораблям наводится долго",
    "squad": "Оперативная группа",
}


def _fit_font_size(text: str, max_width: int, preferred: int, minimum: int = 13, bold: bool = True) -> int:
    size = preferred
    while size > minimum and text_width(text, size, bold=bold) > max_width:
        size -= 1
    return size


class Hud:
    def __init__(self) -> None:
        self._item_tiles: list[tuple[pygame.Rect, str, str]] = []

    def _items_info(self, build, turret_count: int) -> list[tuple[str, int | None, str]]:
        """Список (иконка, значок-число или None, подсказка) для панели модулей."""
        items: list[tuple[str, int | None, str]] = [
            (build.weapon, None, f"{WEAPON_NAMES[build.weapon]} (залп: {build.projectile_count})")
        ]
        for key, getter in _STAT_BADGES:
            val = getter(build)
            if key == "turret":
                val = turret_count
            if val > 0:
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
        enemy_count: int = 0,
        enemy_alert: bool = False,
        frigate_count: int = 0,
        frigates_left: int = 0,
        frigate_notice: str = "",
        pause_label: str = "Esc",
    ) -> None:
        w, h = surface.get_size()

        # === ЛЕВАЯ ПАНЕЛЬ СОСТОЯНИЯ ===
        left_w = max(238, min(324, int(w * 0.25)))
        left_panel = pygame.Rect(14, 14, left_w, 168)
        draw_panel(surface, left_panel, accent=(80, 150, 235), alpha=232, radius=14, brackets=False)

        # Кредиты: подпись ставится строго за фактической шириной числа
        draw_coin(surface, (left_panel.left + 25, left_panel.top + 24), 10)
        cred_text = str(credits)
        draw_text(surface, cred_text, (left_panel.left + 41, left_panel.top + 24), 24, (255, 218, 100),
                  bold=True, anchor="midleft", shadow=False)
        cred_label_x = left_panel.left + 49 + text_width(cred_text, 24, bold=True)
        if cred_label_x + 62 < left_panel.right:
            draw_text(surface, "кредитов", (cred_label_x, left_panel.top + 25), 15, (185, 202, 228), anchor="midleft", shadow=False)

        pygame.draw.line(surface, (52, 72, 104), (left_panel.left + 16, left_panel.top + 44),
                         (left_panel.right - 16, left_panel.top + 44), 1)

        # Полоска здоровья корабля: подпись и значение на отдельной строке НАД полоской
        draw_text(surface, "Корабль", (left_panel.left + 16, left_panel.top + 61), 15, (178, 208, 245),
                  bold=True, anchor="midleft", shadow=False)
        draw_text(surface, f"{player_hp} / {player_max_hp}", (left_panel.right - 16, left_panel.top + 61),
                  14, (232, 242, 255), bold=True, anchor="midright", shadow=False)
        hp_bar = pygame.Rect(left_panel.left + 16, left_panel.top + 73, left_panel.width - 32, 13)
        pygame.draw.rect(surface, (9, 15, 27), hp_bar, border_radius=6)
        ratio = max(0.0, min(1.0, player_hp / max(1, player_max_hp)))
        fill_w = round(hp_bar.width * ratio)
        col_hp = (80, 228, 132) if ratio > 0.5 else ((255, 205, 75) if ratio > 0.25 else (255, 95, 95))
        if fill_w > 0:
            pygame.draw.rect(surface, col_hp, pygame.Rect(hp_bar.x, hp_bar.y, fill_w, hp_bar.height), border_radius=6)
            pygame.draw.line(surface, tuple(min(255, c + 35) for c in col_hp),
                             (hp_bar.x + 4, hp_bar.y + 2), (hp_bar.x + max(4, fill_w - 4), hp_bar.y + 2), 1)
        pygame.draw.rect(surface, (105, 148, 200), hp_bar, width=1, border_radius=6)

        # Текущее оружие
        draw_item_icon(surface, build.weapon, (left_panel.left + 28, left_panel.top + 107), 28)
        draw_text(surface, WEAPON_NAMES.get(build.weapon, build.weapon), (left_panel.left + 47, left_panel.top + 107),
                  18, (232, 241, 255), bold=True, anchor="midleft", shadow=False)

        # Статусная плашка внизу: никогда не выходит за пределы панели
        status_rect = pygame.Rect(left_panel.left + 14, left_panel.top + 130, left_panel.width - 28, 27)
        if stacks > 0:
            pygame.draw.rect(surface, (48, 35, 19), status_rect, border_radius=8)
            pygame.draw.rect(surface, (175, 118, 44), status_rect, width=1, border_radius=8)
            draw_item_icon(surface, "fire_rate", (status_rect.left + 16, status_rect.centery), 20)
            bonus_label = f"Бонус огня ×{stacks}"
            bsize = _fit_font_size(bonus_label, status_rect.width - 44, 15, 13)
            draw_text(surface, bonus_label, (status_rect.left + 31, status_rect.centery), bsize,
                      (255, 205, 105), bold=True, anchor="midleft", shadow=False)
        else:
            pygame.draw.rect(surface, (20, 30, 48), status_rect, border_radius=8)
            draw_item_icon(surface, "spread", (status_rect.left + 16, status_rect.centery), 19)
            volley_label = f"Снарядов в залпе: {build.projectile_count}"
            vsize = _fit_font_size(volley_label, status_rect.width - 42, 14, 12, bold=False)
            draw_text(surface, volley_label, (status_rect.left + 29, status_rect.centery), vsize,
                      (186, 205, 232), anchor="midleft", shadow=False)

        # === ЦЕНТРАЛЬНАЯ ПАНЕЛЬ ВОЛНЫ ===
        cw_panel = min(372, max(254, int(w * 0.31)))
        center_panel = pygame.Rect(w // 2 - cw_panel // 2, 14, cw_panel, 98)
        draw_panel(surface, center_panel, accent=(95, 175, 255), alpha=228, radius=14, brackets=False)

        inner_w = center_panel.width - 32
        total_w = getattr(waves, "total_waves", TOTAL_WAVES)
        raider_total = getattr(waves, "raider_total", 0)
        if waves.in_break:
            seconds_left = max(0, math.ceil((waves.break_ends_at - now) / 1000))
            t1 = f"Передышка перед волной {waves.wave}/{TOTAL_WAVES}"
            t2 = f"Отдых: {seconds_left} с"
            draw_text(surface, t1, (w // 2, center_panel.top + 22),
                      _fit_font_size(t1, inner_w, 21, 16), (255, 215, 110), bold=True, anchor="center")
            draw_text(surface, t2, (w // 2, center_panel.top + 59),
                      _fit_font_size(t2, inner_w, 18, 14), (150, 235, 255), bold=True, anchor="center")
        elif getattr(waves, "has_boss_wave", getattr(waves, "is_final_wave", False)):
            title = f"Волна {waves.wave}/{total_w}  •  ФИНАЛЬНЫЙ БОСС"
            tsize = _fit_font_size(title, inner_w, 21, 15)
            draw_text(surface, title, (w // 2, center_panel.top + 18), tsize, (255, 190, 195),
                      bold=True, anchor="midtop")
            draw_text(surface, "Победите линкор, чтобы открыть планету!",
                      (w // 2, center_panel.top + 59), 14, (235, 185, 200), bold=True, anchor="center")
        else:
            title = f"Волна {waves.wave}/{total_w}" + (f"  •  камней: {waves.total}" if waves.total else "  •  ФИНАЛЬНАЯ ВОЛНА")
            tsize = _fit_font_size(title, inner_w, 21, 15)
            draw_text(surface, title, (w // 2, center_panel.top + 18), tsize, (205, 234, 255),
                      bold=True, anchor="midtop")
            bar = pygame.Rect(center_panel.left + 22, center_panel.top + 50, center_panel.width - 44, 12)
            pygame.draw.rect(surface, (11, 18, 32), bar, border_radius=6)
            prog = min(1.0, waves.resolved / max(1, waves.total))
            if prog > 0:
                pygame.draw.rect(surface, (95, 195, 255), pygame.Rect(bar.x, bar.y, max(4, round(bar.width * prog)), bar.height), border_radius=6)
            pygame.draw.rect(surface, (110, 160, 220), bar, width=1, border_radius=6)
            draw_text(surface, f"{waves.resolved} из {waves.total}  •  сбито: {waves.killed}",
                      (w // 2, bar.bottom + 10), 14, (186, 206, 234), anchor="midtop", shadow=False)

        if (waves.enemy_total > 0 or raider_total > 0) and not waves.in_break:
            left = (waves.enemies_left(enemy_count) if raider_total == 0 else
                    (max(0, waves.raider_total - waves.raiders_spawned) + enemy_count))
            chip = pygame.Rect(center_panel.left, center_panel.bottom + 8, center_panel.width, 32)
            draw_panel(surface, chip, accent=(255, 120, 50) if raider_total > 0 else (235, 75, 95), alpha=230, radius=10, brackets=False)
            kind_lbl = "разбойники" if raider_total > 0 else "истребители"
            label = (f"ВНИМАНИЕ: {kind_lbl}!" if enemy_alert else f"Разбойники: осталось {left} · в бою {enemy_count}" if raider_total > 0
                     else f"Истребители: осталось {left} · в бою {enemy_count}")
            lsize = _fit_font_size(label, chip.width - 34, 14, 11)
            pulse = math.sin(now * 0.012) > 0
            dot_col = (255, 95, 110) if (not enemy_alert or pulse) else (150, 45, 60)
            pygame.draw.circle(surface, dot_col, (chip.left + 14, chip.centery), 4)
            draw_text(surface, label, (chip.centerx + 6, chip.centery), lsize,
                      (255, 195, 205) if enemy_alert else (242, 212, 218), bold=True, anchor="center", shadow=False)

        if waves.frigate_total > 0 and not waves.in_break:
            extra_offset = 40 if ((waves.enemy_total > 0 or raider_total > 0) and not waves.in_break) else 0
            fchip = pygame.Rect(center_panel.left, center_panel.bottom + 8 + extra_offset, center_panel.width, 32)
            draw_panel(surface, fchip, accent=(255, 145, 45), alpha=232, radius=10, brackets=False)
            active_f = frigate_count
            if frigate_notice:
                flabel = frigate_notice
            else:
                flabel = f"Фрегаты: осталось {max(frigates_left, active_f)} (в бою {active_f})"
            flsize = _fit_font_size(flabel, fchip.width - 32, 14, 12)
            pygame.draw.circle(surface, (255, 160, 55), (fchip.left + 14, fchip.centery), 4)
            draw_text(surface, flabel, (fchip.centerx + 6, fchip.centery), flsize,
                      (255, 224, 175), bold=True, anchor="center", shadow=False)

        # === ПРАВЫЙ ВЕРХНИЙ УГОЛ: ПАУЗА И ПАНЕЛЬ ПРЕДМЕТОВ ===
        esc_chip = pygame.Rect(w - 176, 14, 162, 34)
        draw_panel(surface, esc_chip, accent=(110, 135, 175), alpha=216, radius=17, brackets=False)
        pause_txt = f"{pause_label} — пауза"
        draw_text(surface, pause_txt, esc_chip.center, _fit_font_size(pause_txt, esc_chip.width - 16, 16, 11),
                  (210, 224, 245), bold=True, anchor="center", shadow=False)

        items = self._items_info(build, turret_count)
        tile_size = 44
        gap = 6
        max_cols_by_space = max(3, (int(w * 0.28) - 20) // (tile_size + gap))
        cols = min(6, max(3, min(len(items), max_cols_by_space)))
        rows = math.ceil(len(items) / cols)
        panel_w = cols * (tile_size + gap) - gap + 20
        panel_h = rows * (tile_size + gap) - gap + 44
        item_panel = pygame.Rect(w - panel_w - 14, 56, panel_w, panel_h)
        draw_panel(surface, item_panel, accent=(95, 170, 235), alpha=222, radius=12, brackets=False)
        draw_text(surface, "Модули и предметы", (item_panel.left + 11, item_panel.top + 9), 14,
                  (180, 206, 238), bold=True, shadow=False)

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
            accent_col = CATEGORY_COLORS.get(icon_key, (95, 165, 230))
            bg_col = tuple(round(18 + c * (0.22 if hovered else 0.12)) for c in accent_col)
            pygame.draw.rect(surface, bg_col, tile_rect, border_radius=10)
            pygame.draw.rect(surface, accent_col if hovered else tuple(round(c * 0.68) for c in accent_col),
                             tile_rect, width=1, border_radius=10)
            draw_item_icon(surface, icon_key, tile_rect.center, 34)

            if count is not None:
                badge_c = (tile_rect.right - 3, tile_rect.bottom - 3)
                pygame.draw.circle(surface, (12, 20, 34), badge_c, 10)
                pygame.draw.circle(surface, accent_col, badge_c, 10, width=1)
                draw_text(surface, str(count), badge_c, 12, (240, 247, 255), bold=True, anchor="center", shadow=False)

        if hovered_tip:
            tip_w = min(w - 28, max(210, text_width(hovered_tip, 16, bold=True) + 34))
            tip_rect = pygame.Rect(w - tip_w - 14, item_panel.bottom + 8, tip_w, 38)
            draw_panel(surface, tip_rect, accent=(120, 200, 255), alpha=245, radius=10, brackets=False)
            draw_text(surface, hovered_tip, tip_rect.center,
                      _fit_font_size(hovered_tip, tip_w - 20, 16, 12), (238, 246, 255), bold=True, anchor="center")
