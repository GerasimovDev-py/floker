"""Экран «Космическая станция»: крупные иконки улучшений корабля, превью «Выбрано» и пустые слоты."""

from __future__ import annotations

import math

import pygame

from ..constants import MAX_STATION_UPGRADE_LEVEL
from ..sprites import get_player_ship_hd_sprite, make_glow_texture
from ..systems.bank import BankStorage
from ..systems.progression import (
    ABILITY_STATION_STATS,
    BASE_STATION_STATS,
    STATION_UPGRADES,
    is_station_upgrade_maxed,
    is_station_upgrade_unlocked,
    station_effect_label,
    station_upgrade_cost,
    xp_to_next,
)
from .fonts import draw_text
from .icons import draw_coin, draw_item_icon
from .theme import draw_button, draw_keycap_hint, draw_panel
from .xp_bar import draw_player_xp_panel


def _fit_size(text: str, base_size: int, min_size: int, max_width: int, bold: bool = False) -> int:
    """Подбирает максимальный кегль, при котором текст целиком помещается в `max_width`."""
    from .fonts import text_width

    sz = base_size
    while sz > min_size and text_width(text, sz, bold=bold) > max_width:
        sz -= 1
    return max(8, sz)


def _wrap_words(text: str, size: int, max_width: int, bold: bool = False) -> list[str]:
    """Переносит текст по словам под заданную ширину в пикселях (через точную ширину шрифта)."""
    from .fonts import text_width

    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if not cur or text_width(cand, size, bold=bold) <= max_width:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


class SpaceStationUI:
    """Страница Космической станции слева «Улучшения», справа корабль «Выбрано» и пустые слоты продажи."""

    def __init__(self) -> None:
        self.tab = 0
        self.selected = 0
        self._tab_rects: list[pygame.Rect] = []
        self._cards: list[pygame.Rect] = []
        self._back_rect = pygame.Rect(0, 0, 200, 46)
        self.note_text = ""
        self.note_color = (180, 220, 255)
        self.note_until = 0
        self._station_glow: pygame.Surface | None = None
        self._ship_rect = pygame.Rect(0, 0, 0, 0)
        self._selected_label_pos = (0, 0)
        self._detail_rect = pygame.Rect(0, 0, 0, 0)

    def open(self) -> None:
        self.tab = 0
        self.selected = 0
        self.note_text = ""
        self.note_until = 0

    def _stat_keys(self) -> list[str]:
        return list(BASE_STATION_STATS if self.tab == 0 else ABILITY_STATION_STATS)

    def _switch_tab(self, tab: int) -> None:
        self.tab = 1 if tab else 0
        self.selected = 0

    def _buy_index(self, index: int, storage: BankStorage) -> str:
        keys = self._stat_keys()
        if not (0 <= index < len(keys)):
            return "denied"
        stat_id = keys[index]
        status, cost = storage.buy_station_upgrade(stat_id)
        name = STATION_UPGRADES[stat_id]["name"]
        now = pygame.time.get_ticks()
        self.note_until = now + 3600
        if status == "ok":
            self.note_text = f"Установлено: «{name}» (-{cost} кред.)"
            self.note_color = (120, 245, 165)
            return "bought"
        if status == "locked":
            req = STATION_UPGRADES[stat_id]["req_level"]
            self.note_text = f"«{name}»: нужен {req} ур. игрока (у вас {storage.get_player_level()})"
            self.note_color = (255, 165, 105)
        elif status == "poor":
            self.note_text = f"Мало кредитов в банке: нужно {cost} (есть {storage.bank})"
            self.note_color = (255, 115, 120)
        elif status == "max":
            self.note_text = f"«{name}» уже прокачано до максимума"
            self.note_color = (135, 215, 255)
        else:
            self.note_text = "Неизвестное улучшение"
            self.note_color = (255, 115, 120)
        return "denied"

    def handle_event(self, event: pygame.event.Event, storage: BankStorage) -> str | None:
        count = len(self._stat_keys())
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "back"
            if event.key == pygame.K_TAB:
                self._switch_tab(1 - self.tab)
                return "ui"
            if event.key in (pygame.K_UP, pygame.K_w):
                self.selected = (self.selected - 1) % count
                return "ui"
            if event.key in (pygame.K_DOWN, pygame.K_s):
                self.selected = (self.selected + 1) % count
                return "ui"
            if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                return self._buy_index(self.selected, storage)
            for idx in range(count):
                if event.key == getattr(pygame, f"K_{idx + 1}", None):
                    self.selected = idx
                    return self._buy_index(idx, storage)
        elif event.type == pygame.MOUSEMOTION:
            for idx, rect in enumerate(self._cards):
                if rect.collidepoint(event.pos):
                    self.selected = idx
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._back_rect.collidepoint(event.pos):
                return "back"
            for ti, tr in enumerate(self._tab_rects):
                if tr.collidepoint(event.pos):
                    self._switch_tab(ti)
                    return "ui"
            for idx, rect in enumerate(self._cards):
                if rect.collidepoint(event.pos):
                    self.selected = idx
                    return self._buy_index(idx, storage)
        return None

    def _draw_price_button(self, surface: pygame.Surface, rect: pygame.Rect, cost: int,
                          can_afford: bool, hover: bool) -> None:
        if not can_afford:
            bg, bcol, tcol = (34, 40, 52), (72, 82, 100), (130, 140, 160)
        elif hover:
            bg, bcol, tcol = (72, 54, 22), (255, 206, 85), (255, 244, 210)
        else:
            bg, bcol, tcol = (52, 40, 20), (205, 160, 60), (255, 222, 130)
        pygame.draw.rect(surface, bg, rect, border_radius=10)
        pygame.draw.rect(surface, bcol, rect, width=2, border_radius=10)
        lbl = f"{cost} кр." if rect.width < 120 else f"{cost} кред."
        sz = 12 if rect.width < 120 else (14 if rect.height >= 34 else 13)
        draw_coin(surface, (rect.left + 18, rect.centery), 7)
        draw_text(surface, lbl, (rect.left + 31, rect.centery), sz, tcol, bold=True, anchor="midleft")

    def draw(self, surface: pygame.Surface, storage: BankStorage) -> None:
        w, h = surface.get_size()
        now = pygame.time.get_ticks()
        mouse = pygame.mouse.get_pos()

        veil = pygame.Surface((w, h), pygame.SRCALPHA)
        veil.fill((4, 8, 18, 150))
        surface.blit(veil, (0, 0))

        # === Верхняя шапка ===
        compact = w < 1150
        title_sz = 24 if compact else 36
        draw_text(surface, "КОСМИЧЕСКАЯ СТАНЦИЯ", (24 if compact else 30, 10 if compact else 14), title_sz, family="title", bold=True,
                  gradient=((225, 250, 255), (85, 175, 255)), glow=(45, 130, 240), spacing=2, anchor="topleft")
        sub_text = "Ангар улучшений корабля" if compact else "Орбитальный ангар: постоянные улучшения корабля работают во всех забегах"
        draw_text(surface, sub_text, (26 if compact else 32, 46 if compact else 62), 12 if compact else 15,
                  (170, 192, 225), anchor="topleft", shadow=False)

        # Единая XP-панель и банк справа: текст, полоска и числа ровно на одной линии внутри рамки
        bank_w = 228 if compact else 296
        bank_rect = pygame.Rect(w - bank_w - 20, 10 if compact else 14, bank_w, 32 if compact else 36)
        draw_panel(surface, bank_rect, accent=(235, 180, 60), alpha=232, radius=10, brackets=False)
        draw_coin(surface, (bank_rect.left + 22, bank_rect.centery), 9)
        draw_text(surface, f"Банк: {storage.bank} кред.", (bank_rect.left + 40, bank_rect.centery),
                  15 if compact else 17, (255, 225, 125), bold=True, anchor="midleft")

        xp_rect = pygame.Rect(w - bank_w - 20, bank_rect.bottom + 6, bank_w, 34 if compact else 38)
        draw_player_xp_panel(surface, storage.get_player_level(), storage.get_xp(), xp_to_next(storage.get_player_level()), xp_rect)

        # === Левая панель «Улучшения» ===
        bottom_bar_top = h - 62
        panel_top = 96 if compact else 110
        panel_left = pygame.Rect(26 if compact else 30, panel_top, min(600, int(w * 0.44)), bottom_bar_top - panel_top - 10)
        draw_panel(surface, panel_left, accent=(95, 180, 255), alpha=236, radius=16)
        draw_text(surface, "Улучшения", (panel_left.left + 18, panel_left.top + 8), 22 if compact else 24, (220, 240, 255),
                  bold=True, anchor="topleft")

        # Вкладки: «Корабль» (базовые статы) и «Способности» (дорогие улучшения активных способностей)
        tab_y = panel_left.top + (36 if compact else 40)
        tab_w = min(210, (panel_left.width - 44) // 2)
        self._tab_rects = [
            pygame.Rect(panel_left.left + 16, tab_y, tab_w, 32),
            pygame.Rect(panel_left.left + 22 + tab_w, tab_y, tab_w, 32),
        ]
        for ti, lbl in enumerate(("Корабль", f"Способности ({len(ABILITY_STATION_STATS)})")):
            draw_button(surface, self._tab_rects[ti], lbl, accent=(95, 195, 255) if self.tab == ti else (110, 130, 175),
                        hover=self._tab_rects[ti].collidepoint(mouse) or self.tab == ti, size=14 if compact else 15)

        keys = self._stat_keys()
        n_cards = len(keys)
        header_h = 84
        area_top = panel_left.top + header_h
        avail_h = panel_left.bottom - area_top - 12
        gap = 8

        detail_w = panel_left.width - 28
        wrap_sz = 14 if detail_w >= 440 else 12
        sel_id_pre = keys[self.selected % len(keys)]
        desc_lines = _wrap_words(STATION_UPGRADES[sel_id_pre]["desc"], wrap_sz, detail_w - 32)
        natural_detail_h = 64 + len(desc_lines) * (wrap_sz + 6) + 12
        if n_cards <= 5:
            has_detail = avail_h >= (5 * 76 + 4 * gap) + natural_detail_h + 12
            if has_detail:
                card_h = min(124, max(76, (avail_h - natural_detail_h - 12 - 4 * gap) // 5))
            else:
                card_h = max(56, (avail_h - 4 * gap) // 5)
            used_cards_h = 5 * card_h + 4 * gap
            detail_h = (avail_h - used_cards_h - 12) if has_detail else 0
        else:
            # 7 карточек способностей — компактные строки, строго внутри высоты панели
            gap = 6 if avail_h < 460 else 8
            room_for_cards = avail_h - (n_cards - 1) * gap
            reserve_detail = 108 if room_for_cards >= (n_cards * 50 + 108) else 0
            card_h = int(min(72, max(36, (room_for_cards - reserve_detail) // n_cards)))
            used_cards_h = n_cards * card_h + (n_cards - 1) * gap
            detail_h = max(0, avail_h - used_cards_h - 10) if reserve_detail else 0

        self._cards = []
        for idx, stat_id in enumerate(keys):
            info = STATION_UPGRADES[stat_id]
            card = pygame.Rect(panel_left.left + 14, area_top + idx * (card_h + gap), panel_left.width - 28, card_h)
            self._cards.append(card)

            stat_lvl = storage.get_stat_level(stat_id)
            player_lvl = storage.get_player_level()
            req = info["req_level"]
            unlocked = is_station_upgrade_unlocked(stat_id, player_lvl)
            maxed = is_station_upgrade_maxed(stat_id, stat_lvl)
            cost = station_upgrade_cost(stat_id, stat_lvl, player_lvl)
            can_afford = storage.bank >= cost
            is_sel = self.selected == idx or card.collidepoint(mouse)

            accent = info["accent"] if unlocked else (95, 105, 125)
            draw_panel(surface, card, accent=accent, alpha=250 if is_sel else 232, radius=12, brackets=False)
            if is_sel:
                pygame.draw.rect(surface, accent, card, width=2, border_radius=12)

            narrow_card = card.width < 420
            # Крупная иконка в собственной светящейся рамке — сразу понятно, что прокачиваешь
            ib_size = min(80 if not narrow_card else 56, card_h - (20 if not narrow_card else 18))
            ib_size = max(38, ib_size)
            ib_rect = pygame.Rect(card.left + (10 if narrow_card else 12), card.centery - ib_size // 2, ib_size, ib_size)
            frame_surf = pygame.Surface((ib_size, ib_size), pygame.SRCALPHA)
            pygame.draw.rect(frame_surf, (*accent, 38), frame_surf.get_rect(), border_radius=11)
            pygame.draw.rect(frame_surf, (*accent, 150), frame_surf.get_rect(), width=1, border_radius=11)
            surface.blit(frame_surf, ib_rect.topleft)
            draw_item_icon(surface, info["icon"], ib_rect.center, max(20, ib_size - 8))

            # Кнопка цены справа по центру карточки
            btn_w = 146 if card.width >= 430 else (102 if narrow_card else 126)
            btn_h = max(24, min(46, card_h - 16)) if card_h < 76 else min(46, card_h - 24)
            btn_rect = pygame.Rect(card.right - btn_w - (10 if narrow_card else 12), card.centery - btn_h // 2, btn_w, btn_h)

            # Три текстовые строки распределены равномерно по высоте карточки, кегль подгоняется под ширину
            tx = ib_rect.right + (10 if narrow_card else 14)
            max_txt_w = max(60, btn_rect.left - tx - 10)
            s_name = _fit_size(info["name"], 13 if card_h < 56 else (19 if card_h >= 100 else (18 if card_h >= 90 else 16)),
                               10 if card_h < 56 else (11 if narrow_card else 13), max_txt_w, bold=True)
            s_mid = _fit_size("XXX", 12 if card_h < 56 else (15 if card_h >= 92 else (14 if card_h >= 86 else 13)),
                              10, max_txt_w, bold=True)
            s_sub = _fit_size("XXX", 10 if card_h < 56 else (13 if card_h >= 84 else (12 if card_h >= 80 else 11)),
                              9 if card_h < 56 else 10, max_txt_w, bold=False)

            max_lvl = info.get("max_level", MAX_STATION_UPGRADE_LEVEL)
            name_txt = info["name"] if card_h >= 76 else f"{info['name']} ({stat_lvl}/{max_lvl})"
            name_y = card.top + round(card_h * (0.12 if card_h >= 76 else 0.20))
            draw_text(surface, name_txt, (tx, name_y), s_name,
                      (238, 246, 255) if unlocked else (170, 182, 200), bold=True, anchor="topleft", shadow=False)

            cur_lbl = station_effect_label(stat_id, stat_lvl)
            nxt_lbl = station_effect_label(stat_id, max_lvl if maxed else stat_lvl + 1)
            eff_text = (f"{cur_lbl} → {nxt_lbl}" if unlocked and not maxed else cur_lbl)
            s_eff_fit = _fit_size(eff_text, s_mid, 10, max_txt_w, bold=True)
            draw_text(surface, eff_text, (tx, card.top + round(card_h * (0.43 if card_h >= 76 else 0.58))), s_eff_fit,
                      accent if unlocked else (150, 162, 182), bold=True, anchor="topleft", shadow=False)
            if card_h >= 76:
                if not unlocked:
                    req_txt = f"Требуется {req} ур. игрока (у вас {player_lvl})" if max_txt_w >= 200 else f"Нужен {req} ур. (есть {player_lvl})"
                    draw_text(surface, req_txt, (tx, card.top + round(card_h * 0.73)), _fit_size(req_txt, s_sub, 10, max_txt_w),
                              (255, 138, 120), bold=True, anchor="topleft", shadow=False)
                else:
                    sub_txt = f"Уровень {stat_lvl}/{max_lvl}" if narrow_card else f"Уровень прокачки {stat_lvl}/{max_lvl}"
                    draw_text(surface, sub_txt, (tx, card.top + round(card_h * 0.73)), s_sub,
                              (140, 210, 240) if not maxed else (125, 235, 170), anchor="topleft", shadow=False)
            elif not unlocked:
                draw_text(surface, f"Нужен {req} ур.", (tx, card.top + round(card_h * 0.80)), 10,
                          (255, 138, 120), bold=True, anchor="topleft", shadow=False)

            if not unlocked:
                draw_button(surface, btn_rect, f"С {req} ур.", accent=(110, 120, 140), enabled=False, size=14 if btn_h >= 36 else 12)
            elif maxed:
                draw_button(surface, btn_rect, "МАКС.", accent=(110, 200, 140), enabled=False, size=14 if btn_h >= 36 else 12)
            else:
                self._draw_price_button(surface, btn_rect, cost, can_afford, is_sel)

        # Панель подробного описания выбранного улучшения — заполняет нижнюю часть левого блока с пользой
        self._detail_rect = pygame.Rect(0, 0, 0, 0)
        if detail_h >= (64 if n_cards > 5 else 96):
            sel_id = keys[self.selected % len(keys)]
            info = STATION_UPGRADES[sel_id]
            stat_lvl = storage.get_stat_level(sel_id)
            unlocked = is_station_upgrade_unlocked(sel_id, storage.get_player_level())
            d_rect = pygame.Rect(panel_left.left + 14, area_top + used_cards_h + 12, panel_left.width - 28, detail_h)
            self._detail_rect = d_rect
            draw_panel(surface, d_rect, accent=(95, 140, 195), alpha=220, radius=12, brackets=False)
            draw_item_icon(surface, info["icon"], (d_rect.left + 40, d_rect.top + 38), 48 if d_rect.height >= 140 else 40)
            small_d = n_cards > 5 and d_rect.height < 96
            if small_d:
                draw_text(surface, f"{info['name']} • {station_effect_label(sel_id, stat_lvl)}",
                          (d_rect.left + 70, d_rect.top + 14), 13, (230, 242, 255), bold=True, anchor="topleft")
            else:
                draw_text(surface, info["name"], (d_rect.left + 74, d_rect.top + 12), 18, (230, 242, 255), bold=True, anchor="topleft")
                draw_text(surface, f"Сейчас: {station_effect_label(sel_id, stat_lvl)}", (d_rect.left + 74, d_rect.top + 36),
                          13, info["accent"], bold=True, anchor="topleft", shadow=False)
            wrap_sz = 14 if d_rect.width >= 440 and not small_d else 12
            lines = _wrap_words(info["desc"], wrap_sz, d_rect.width - 32)
            max_lines = max(1, (d_rect.height - (36 if small_d else 60)) // (wrap_sz + 6))
            for li, line in enumerate(lines[:max_lines]):
                draw_text(surface, line, (d_rect.left + 16, d_rect.top + (40 if small_d else 64) + li * (wrap_sz + 6)), wrap_sz,
                          (190, 210, 235) if unlocked else (205, 165, 150), anchor="topleft", shadow=False)

        # === Правая зона: корабль «Выбрано» и слоты новых кораблей снизу ===
        right_x = panel_left.right + 24
        right_w = w - (20 if compact else 30) - right_x

        slots_area_bottom = bottom_bar_top - 10
        slots_h = min(136, max(96, int(h * 0.18)))
        cells_top = slots_area_bottom - slots_h
        slots_header_y = cells_top - 28

        ship_zone_top = panel_left.top
        ship_zone_bottom = slots_header_y - 10
        ship_zone_h = max(180, ship_zone_bottom - ship_zone_top)
        ship_cx = right_x + int(right_w * (0.40 if compact else 0.38))
        ship_px = min(180, max(96, int(ship_zone_h * 0.42)))
        ship_cy = ship_zone_top + 28 + ship_px / 2.0 + max(0, ship_zone_h - (46 + ship_px + 128)) * 0.22

        draw_text(surface, "Текущий корпус", (ship_cx, ship_zone_top + 4), 14 if compact else 16,
                  (160, 195, 230), bold=True, anchor="midtop")
        if self._station_glow is None:
            self._station_glow = pygame.transform.smoothscale(make_glow_texture(90, (45, 140, 230)), (300, 220))
        surface.blit(self._station_glow, self._station_glow.get_rect(center=(ship_cx, round(ship_cy))), special_flags=pygame.BLEND_RGB_ADD)

        bob = math.sin(now * 0.003) * 4.0
        ship_img = get_player_ship_hd_sprite()
        ship_big = pygame.transform.smoothscale(ship_img, (ship_px, ship_px))
        rect_ship = ship_big.get_rect(center=(round(ship_cx), round(ship_cy + bob)))
        self._ship_rect = rect_ship.copy()
        surface.blit(ship_big, rect_ship)

        pad_w = round(ship_px * 1.2)
        pad_rect = pygame.Rect(round(ship_cx - pad_w / 2), rect_ship.bottom - 2, pad_w, 14 if compact else 18)
        pygame.draw.ellipse(surface, (22, 42, 66), pad_rect)
        pygame.draw.ellipse(surface, (85, 195, 255), pad_rect, width=2)

        sel_label_y = rect_ship.bottom + (12 if compact else 22)
        self._selected_label_pos = (ship_cx, sel_label_y)
        draw_text(surface, "Выбрано", (ship_cx, sel_label_y), 20 if compact else 25,
                  (115, 245, 165), bold=True, anchor="midtop", shadow=True)

        st = storage.get_stat_levels()
        hp_bonus = st["ship_hp"] * 20
        spd_pct = round(st["ship_speed"] * 8)
        bs_pct = round(st["bullet_speed"] * 10)
        cd_pct = round(min(0.6, st["dash_cooldown"] * 0.06) * 100)
        dr_pct = round(st["dash_range"] * 12)
        sum_y = sel_label_y + (28 if compact else 36)
        draw_text(surface, f"+{hp_bonus} HP · +{spd_pct}% скор. · +{bs_pct}% пуль" if compact else f"Бонусы: +{hp_bonus} HP · +{spd_pct}% скор. · +{bs_pct}% пуль",
                  (ship_cx, sum_y), 11 if compact else 13, (150, 215, 245), anchor="midtop", shadow=False)
        draw_text(surface, f"Дэш: КД -{cd_pct}% · дальн. +{dr_pct}%" if compact else f"Дэш: КД -{cd_pct}% · дальность +{dr_pct}%",
                  (ship_cx, sum_y + (15 if compact else 19)), 11 if compact else 13, (150, 215, 245), anchor="midtop", shadow=False)

        draw_text(surface, "Новые корабли", (right_x + 6, slots_header_y), 15 if compact else 18, (185, 205, 235), bold=True, anchor="topleft")
        if not compact:
            draw_text(surface, "Ячейки новых корпусов", (right_x + right_w - 6, slots_header_y + 3), 12, (125, 145, 175), anchor="topright", shadow=False)

        cells_h = max(70, slots_area_bottom - cells_top)
        gap_c = 12 if compact else 14
        cell_w = (right_w - 2 * gap_c - 12) // 3
        for ci in range(3):
            cr = pygame.Rect(right_x + 6 + ci * (cell_w + gap_c), cells_top, cell_w, cells_h)
            cell_surf = pygame.Surface((cr.width, cr.height), pygame.SRCALPHA)
            pygame.draw.rect(cell_surf, (12, 19, 34, 225), cell_surf.get_rect(), border_radius=12)
            pygame.draw.rect(cell_surf, (52, 68, 96, 220), cell_surf.get_rect(), width=2, border_radius=12)
            surface.blit(cell_surf, cr.topleft)
            arm = 10
            col = (90, 118, 160)
            for sx in (0, 1):
                for sy in (0, 1):
                    px = cr.left + 8 if sx == 0 else cr.right - 9
                    py = cr.top + 8 if sy == 0 else cr.bottom - 9
                    dx = arm if sx == 0 else -arm
                    dy = arm if sy == 0 else -arm
                    pygame.draw.line(surface, col, (px, py), (px + dx, py), 2)
                    pygame.draw.line(surface, col, (px, py), (px, py + dy), 2)

        # Нижняя панель
        self._back_rect = pygame.Rect(w - (206 if compact else 236), bottom_bar_top + 8, 186 if compact else 206, 44)
        draw_button(surface, self._back_rect, "На карту (Esc)", accent=(95, 165, 245),
                    hover=self._back_rect.collidepoint(mouse), size=17 if compact else 19)
        if now < self.note_until and self.note_text:
            draw_text(surface, self.note_text, (panel_left.left + 4, bottom_bar_top + 30), 12 if compact else 15,
                      self.note_color, bold=True, anchor="midleft", shadow=True)
        elif compact:
            draw_text(surface, "W/S: выбор • Tab: вкладка • Enter: купить", (panel_left.left + 4, bottom_bar_top + 30),
                      12, (165, 188, 220), anchor="midleft", shadow=False)
        else:
            draw_keycap_hint(surface, [("W/S", "выбор"), ("Tab", "вкладка"), ("Enter", "купить")],
                             panel_left.left + int(panel_left.width * 0.42), bottom_bar_top + 30, size=12)
