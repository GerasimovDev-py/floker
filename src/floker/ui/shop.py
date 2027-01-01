"""Магазин постоянных улучшений с рероллами и банком (+5% бонуса)."""

import pygame

from ..constants import (
    BANK_DEPOSIT_BONUS,
    BASE_HP_UPGRADE_AMOUNT,
    BASE_REPAIR_FRACTION,
    BASE_MAX_HP,
    MAX_REROLLS_PER_WAVE,
    MAX_SQUAD_SOLDIERS,
    MAX_TURRETS,
    REROLL_BASE_COST,
    REROLL_STEP_COST,
    WEAPON_BASE_DAMAGE,
    WEAPON_BASE_DELAY,
    WEAPON_CARD_PRICES,
    WEAPON_NAMES,
)
from ..systems.build import PlayerBuild
from ..systems.upgrades import UPGRADE_INFO, get_upgrade_cost
from .fonts import draw_text, text_width
from .icons import draw_coin, draw_item_icon
from .theme import CATEGORY_COLORS, draw_button, draw_keycap_hint, draw_panel


def _wrap_text(text: str, max_width: int, size: int = 17, bold: bool = False) -> list[str]:
    """Перенос по реальной ширине строки в пикселях, а не по приблизительному числу символов."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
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


class UpgradeShopUI:
    """Экран паузы после волны: 3 карты, реролл, банк с +5% и переход дальше."""

    def __init__(self) -> None:
        self.wave_number = 1
        self.choices: list[str] = []
        self.bought: set[str] = set()
        self.hovered: int | None = None
        self.rerolls_done = 0       # суммарное число рероллов за уровень — определяет текущую цену
        self.wave_rerolls = 0       # число рероллов в текущем магазине (после одной волны) — лимит 2
        self.locked_from_prev = False  # карты достались из сохранённого набора прошлого магазина
        self.save_cards = False     # игрок явно включил кнопку «Сохранить» для переноса карт на след. волну
        self._base_hp_now: int | None = None
        self._base_max_hp_now: int = BASE_MAX_HP

    def reset_level_rerolls(self) -> None:
        """Сбрасывает накопленную стоимость рероллов при старте нового уровня (планеты)."""
        self.rerolls_done = 0
        self.wave_rerolls = 0

    def open(self, wave_number: int, choices: list[str], locked: bool = False) -> None:
        self.wave_number = wave_number
        self.choices = list(choices)
        self.bought.clear()
        self.hovered = None
        self.locked_from_prev = locked
        # Сохранение карт не действует «вечно»: на каждую новую волну его нужно включить кнопкой заново
        self.save_cards = False
        # Цена реролла НЕ сбрасывается между волнами — сохраняется до конца уровня.
        # Сбрасывается только счётчик рероллов внутри одной волны (лимит MAX_REROLLS_PER_WAVE).
        self.wave_rerolls = 0

    def replace_choices(self, choices: list[str]) -> None:
        self.choices = list(choices)
        self.bought.clear()
        self.rerolls_done += 1
        self.wave_rerolls += 1

    @property
    def reroll_cost(self) -> int:
        return REROLL_BASE_COST + REROLL_STEP_COST * self.rerolls_done

    @property
    def rerolls_left(self) -> int:
        """Сколько рероллов ещё можно сделать после текущей волны (не больше 2)."""
        return max(0, MAX_REROLLS_PER_WAVE - self.wave_rerolls)

    def mark_bought(self, index: int) -> None:
        if 0 <= index < len(self.choices):
            self.bought.add(self.choices[index])

    def toggle_save_cards(self) -> bool:
        """Переключает кнопку «Сохранить»: переносить ли текущие карты в магазин после следующей волны."""
        self.save_cards = not self.save_cards
        return self.save_cards

    def _layout(
        self, w: int, h: int
    ) -> tuple[list[pygame.Rect], pygame.Rect, pygame.Rect, pygame.Rect, pygame.Rect, int]:
        cw = min(350, max(208, int(w * 0.265)))
        ch = min(405, max(315, int(h * 0.40)))
        gap = min(34, max(12, int(w * 0.025)))
        total_w = cw * 3 + gap * 2
        start_x = (w - total_w) // 2
        card_y = max(140, int(h * 0.18))
        cards = [pygame.Rect(start_x + i * (cw + gap), card_y, cw, ch) for i in range(3)]

        btn_y = card_y + ch + max(14, int(h * 0.02))
        btn_h = min(54, max(42, int(h * 0.055)))
        gap_b = min(22, max(10, int(w * 0.014)))
        bw = min(310, max(168, (w - 80 - 3 * gap_b) // 4))
        total_bw = bw * 4 + gap_b * 3
        bx = (w - total_bw) // 2
        reroll_rect = pygame.Rect(bx, btn_y, bw, btn_h)
        save_rect = pygame.Rect(bx + (bw + gap_b), btn_y, bw, btn_h)
        bank_rect = pygame.Rect(bx + 2 * (bw + gap_b), btn_y, bw, btn_h)
        next_rect = pygame.Rect(bx + 3 * (bw + gap_b), btn_y, bw, btn_h)

        bonus_y = btn_y + btn_h + 4
        footer_y = bonus_y + 32
        return cards, reroll_rect, save_rect, bank_rect, next_rect, max(footer_y, bonus_y + 26)

    def handle_event(
        self, event: pygame.event.Event, w: int, h: int, keybinds=None
    ) -> str | None:
        cards, reroll_rect, save_rect, bank_rect, next_rect, _ = self._layout(w, h)
        if keybinds is not None:
            # Назначаемые игроком клавиши/кнопки мыши для магазина
            for action, result in (
                ("buy_1", "buy:0"),
                ("buy_2", "buy:1"),
                ("buy_3", "buy:2"),
                ("bank", "bank"),
                ("reroll", "reroll"),
                ("save_cards", "toggle_save"),
                ("next_wave", "next"),
            ):
                if keybinds.matches_event(action, event):
                    return result
            # Клики мышью по картам и кнопкам продолжают работать независимо от горячих клавиш ниже
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_1, pygame.K_KP1):
                return "buy:0"
            if event.key in (pygame.K_2, pygame.K_KP2):
                return "buy:1"
            if event.key in (pygame.K_3, pygame.K_KP3):
                return "buy:2"
            if event.key == pygame.K_b:
                return "bank"
            if event.key == pygame.K_r:
                return "reroll"
            if event.key == pygame.K_s:
                return "toggle_save"
            if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE, pygame.K_KP_ENTER):
                return "next"
        if event.type == pygame.MOUSEMOTION:
            self.hovered = None
            for i, r in enumerate(cards):
                if r.collidepoint(event.pos):
                    self.hovered = i
                    break
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if reroll_rect.collidepoint(event.pos):
                return "reroll"
            if save_rect.collidepoint(event.pos):
                return "toggle_save"
            if bank_rect.collidepoint(event.pos):
                return "bank"
            if next_rect.collidepoint(event.pos):
                return "next"
            for i, r in enumerate(cards):
                if r.collidepoint(event.pos):
                    return f"buy:{i}"
        return None

    def draw(
        self,
        surface: pygame.Surface,
        credits: int,
        bank: int,
        build: PlayerBuild,
        status_note: str = "",
        bonus_wave_credits: int = 0,
        base_hp: int | None = None,
        base_max_hp: int | None = None,
    ) -> None:
        self._base_hp_now = base_hp
        self._base_max_hp_now = base_max_hp if base_max_hp is not None else BASE_MAX_HP
        w, h = surface.get_size()
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((5, 10, 24, 230))
        surface.blit(overlay, (0, 0))

        cards, reroll_rect, save_rect, bank_rect, next_rect, footer_y = self._layout(w, h)
        mouse_pos = pygame.mouse.get_pos()

        draw_text(
            surface, f"Волна {self.wave_number} пройдена!", (w // 2, 14), 40,
            family="title", bold=True, gradient=((255, 246, 205), (255, 175, 65)),
            glow=(210, 135, 35), spacing=1, anchor="midtop",
        )
        if self.save_cards:
            subtitle = "Сохранение включено: эти карты останутся и после следующей волны"
            sub_color = (125, 245, 165)
        elif self.locked_from_prev:
            subtitle = "Эти карты вы сохранили с прошлого магазина"
            sub_color = (135, 232, 255)
        elif build.weapon_chosen:
            subtitle = f"Оружие закреплено до конца уровня: {WEAPON_NAMES[build.weapon]}. В наградах только модули."
            sub_color = (135, 232, 255)
        else:
            subtitle = "Небо чистое — выберите улучшение или отложите валюту в банк"
            sub_color = (190, 206, 230)
        draw_text(surface, subtitle, (w // 2, 65), 17 if w < 1100 else 18, sub_color, anchor="midtop", shadow=False)

        # Панель валют сверху
        cred_chip = pygame.Rect(w // 2 - 288, 96, 278, 34)
        bank_chip = pygame.Rect(w // 2 + 10, 96, 278, 34)
        draw_panel(surface, cred_chip, accent=(230, 180, 60), alpha=235, radius=17, brackets=False)
        draw_panel(surface, bank_chip, accent=(90, 220, 210), alpha=235, radius=17, brackets=False)
        draw_coin(surface, (cred_chip.left + 20, cred_chip.centery), 11)
        draw_text(surface, f"Кредиты: {credits}", (cred_chip.left + 38, cred_chip.centery), 20, (255, 220, 110), bold=True, anchor="midleft")
        draw_item_icon(surface, "bank", (bank_chip.left + 22, bank_chip.centery), 26)
        draw_text(surface, f"Общий банк: {bank}", (bank_chip.left + 42, bank_chip.centery), 20, (135, 240, 230), bold=True, anchor="midleft")

        for i, (key, rect) in enumerate(zip(self.choices, cards)):
            cost = get_upgrade_cost(key, build)
            is_bought = key in self.bought
            can_afford = credits >= cost and not is_bought
            hovered = i == self.hovered or rect.collidepoint(mouse_pos)
            cat_col = CATEGORY_COLORS.get(key, (100, 180, 255))

            accent = (100, 235, 145) if is_bought else (cat_col if can_afford else (105, 118, 140))
            draw_panel(surface, rect, accent=accent, alpha=247 if hovered else 238, radius=18)

            # Спокойный тёмный медальон с тонким цветным ободком — без ярких двойных колец
            badge_rect = pygame.Rect(rect.centerx - 32, rect.top + 18, 64, 64)
            bg_tint = tuple(round(16 + c * 0.11) for c in cat_col)
            pygame.draw.rect(surface, bg_tint, badge_rect, border_radius=18)
            pygame.draw.rect(surface, cat_col, badge_rect, width=2, border_radius=18)
            pygame.draw.rect(surface, (44, 58, 80), badge_rect.inflate(-8, -8), width=1, border_radius=13)
            draw_item_icon(surface, key, badge_rect.center, 45)

            # Горячая клавиша слева и категория справа
            key_chip = pygame.Rect(rect.left + 13, rect.top + 14, 34, 25)
            pygame.draw.rect(surface, (28, 40, 62), key_chip, border_radius=7)
            pygame.draw.rect(surface, (80, 112, 158), key_chip, width=1, border_radius=7)
            draw_text(surface, str(i + 1), key_chip.center, 15, (218, 234, 255), bold=True, anchor="center", shadow=False)
            category_tag = "ОРУЖИЕ" if key in ("minigun", "rocket") else ("БАЗА" if key in ("base_hp", "turret", "squad", "repair") else "МОДУЛЬ")
            draw_text(surface, category_tag, (rect.right - 15, rect.top + 26), 12, cat_col, bold=True, anchor="midright", shadow=False)

            title, _ = UPGRADE_INFO[key]
            title_size = 20 if rect.width >= 270 else 18
            title_lines = _wrap_text(title, rect.width - 30, title_size, bold=True)[:2]
            ty = rect.top + 90
            for line in title_lines:
                draw_text(surface, line, (rect.centerx, ty), title_size, (244, 249, 255), bold=True, anchor="midtop", shadow=False)
                ty += title_size + 4

            desc_size = 16 if rect.width >= 270 else 15
            desc_lines, desc_y, line_step, level_y, preview_top = self._card_body_layout(
                rect, key, title_lines, title_size, desc_size
            )
            preview_text = self._effect_preview(key, build)
            for line in desc_lines:
                draw_text(surface, line, (rect.centerx, desc_y), desc_size, (204, 217, 236), anchor="midtop", shadow=False)
                desc_y += line_step

            # Наглядное «было → станет» в отдельной компактной плашке
            if preview_text:
                pw = min(rect.width - 34, text_width(preview_text, 14, bold=True) + 28)
                pill = pygame.Rect(rect.centerx - pw // 2, preview_top, pw, 28)
                pygame.draw.rect(surface, (24, 38, 60), pill, border_radius=14)
                pygame.draw.rect(surface, tuple(round(c * 0.62) for c in cat_col), pill, width=1, border_radius=14)
                psize = min(14, max(12, int(pw / max(1, len(preview_text)) * 1.75)))
                draw_text(surface, preview_text, pill.center, psize, (205, 228, 250), bold=True, anchor="center", shadow=False)

            draw_text(surface, self._level_caption(key, build), (rect.centerx, level_y), 14,
                      (164, 186, 220), anchor="midtop", shadow=False)

            # Плашка цены: монета и цена центрированы вместе как единая группа
            cost_label = f"{cost} кред."
            cost_w = text_width(cost_label, 19, bold=True)
            chip_w = min(rect.width - 30, max(152, cost_w + 52))
            chip = pygame.Rect(rect.centerx - chip_w // 2, rect.bottom - 46, chip_w, 33)
            if is_bought:
                pygame.draw.rect(surface, (25, 85, 50), chip, border_radius=16)
                draw_text(surface, "КУПЛЕНО", chip.center, 18, (130, 250, 165), bold=True, anchor="center", shadow=False)
            else:
                pygame.draw.rect(surface, (44, 36, 21) if can_afford else (50, 25, 30), chip, border_radius=16)
                pygame.draw.rect(surface, (190, 142, 45) if can_afford else (125, 65, 70), chip, width=1, border_radius=16)
                group_w = 20 + cost_w
                gx = chip.centerx - group_w // 2
                draw_coin(surface, (gx + 9, chip.centery), 9)
                draw_text(surface, cost_label, (gx + 24, chip.centery), 19,
                          (255, 226, 115) if can_afford else (248, 132, 132), bold=True, anchor="midleft", shadow=False)

        # Кнопки: Реролл | Сохранить (карты) | В банк | Следующая волна
        reroll_ok = credits >= self.reroll_cost and self.rerolls_left > 0
        reroll_label = "Реролл: лимит" if self.rerolls_left <= 0 else f"Реролл ({self.reroll_cost})"
        reroll_size = 20
        while reroll_size > 13 and text_width(reroll_label, reroll_size, bold=True) + 50 > reroll_rect.width:
            reroll_size -= 1
        draw_button(
            surface, reroll_rect, reroll_label, accent=CATEGORY_COLORS["reroll"],
            hover=reroll_rect.collidepoint(mouse_pos) and reroll_ok, enabled=reroll_ok, size=reroll_size, icon_key="reroll",
        )

        save_label = "Сохранено" if self.save_cards else "Сохранить"
        save_size = 20
        while save_size > 13 and text_width(save_label, save_size, bold=True) + 24 > save_rect.width:
            save_size -= 1
        draw_button(
            surface, save_rect, save_label,
            accent=(95, 235, 145) if self.save_cards else (125, 165, 230),
            hover=save_rect.collidepoint(mouse_pos) or self.save_cards, enabled=True, size=save_size,
        )

        bank_ok = credits > 0
        bank_label = f"В банк: +{credits}" if credits > 0 else "В банк"
        bank_size = 20
        while bank_size > 13 and text_width(bank_label, bank_size, bold=True) + 50 > bank_rect.width:
            bank_size -= 1
        draw_button(
            surface, bank_rect, bank_label,
            accent=CATEGORY_COLORS["bank"], hover=bank_rect.collidepoint(mouse_pos) and bank_ok,
            enabled=bank_ok, size=bank_size, icon_key="bank",
        )
        next_label = f"Волна {self.wave_number + 1} →"
        next_size = 21
        while next_size > 13 and text_width(next_label, next_size, bold=True) + 24 > next_rect.width:
            next_size -= 1
        draw_button(
            surface, next_rect, next_label, accent=(95, 175, 255),
            hover=next_rect.collidepoint(mouse_pos), enabled=True, size=next_size,
        )

        # Компактные подписи под кнопками — подгоняются под ширину своей кнопки
        bonus_preview = max(1, round(credits * BANK_DEPOSIT_BONUS)) if credits > 0 else 0
        captions = [
            (reroll_rect, f"Осталось {self.rerolls_left}/{MAX_REROLLS_PER_WAVE} (R)", (168, 188, 218)),
            (save_rect, "Карты сохранятся (S)" if self.save_cards else "Оставить карты (S)",
             (125, 245, 165) if self.save_cards else (168, 188, 218)),
            (bank_rect, f"+5% → итого {credits + bonus_preview}" if credits > 0 else "+5% к банку", (115, 248, 210)),
        ]
        for rect_c, text_c, col_c in captions:
            csz = 13
            while csz > 10 and text_width(text_c, csz, bold=True) > rect_c.width - 8:
                csz -= 1
            draw_text(surface, text_c, (rect_c.centerx, rect_c.bottom + 6), csz, col_c, bold=True, anchor="midtop", shadow=False)

        # Нижняя строка статуса или капов подсказок
        note_y = min(h - 22, max(footer_y, bank_rect.bottom + 44))
        note = status_note
        if note:
            col = (255, 215, 115) if ("Недостаточно" in note or "уже куплено" in note or "Лимит" in note) else (165, 235, 255)
            note_size = min(18, max(13, int((w - 80) / max(1, len(note)) * 1.65)))
            draw_text(surface, note, (w // 2, note_y), note_size, col, bold=True, shadow=True, anchor="midtop")
        else:
            draw_keycap_hint(
                surface,
                [("1/2/3", "купить"), ("R", "реролл"), ("S", "сохранить"), ("B", "в банк"), ("Enter", "к волне")],
                w // 2, note_y + 8, size=15,
            )

    @staticmethod
    def _card_body_layout(
        rect: pygame.Rect,
        key: str,
        title_lines: list[str],
        title_size: int,
        desc_size: int,
    ) -> tuple[list[str], int, int, int, int]:
        """Считает непересекающиеся зоны текста, плашки «было→станет», уровня и цены внутри карты."""
        ty = rect.top + 90 + len(title_lines) * (title_size + 4)
        level_y = rect.bottom - 70
        preview_top = level_y - 42
        desc_y = max(ty + 6, rect.top + 122)
        line_step = desc_size + 7
        avail = preview_top - 6 - desc_y
        max_lines = max(1, min(4, avail // line_step))
        lines = _wrap_text(UPGRADE_INFO[key][1], rect.width - 32, desc_size)[:max_lines]
        return lines, desc_y, line_step, level_y, preview_top

    def _effect_preview(self, key: str, build: PlayerBuild) -> str:
        if key in WEAPON_CARD_PRICES:
            return f"Урон {WEAPON_BASE_DAMAGE[key]} · раз в {WEAPON_BASE_DELAY[key]} мс"
        lvl = build.levels.get(key, 0)
        if key == "move_speed":
            return f"Скорость: {round(100 * 1.15 ** lvl)}% → {round(100 * 1.15 ** (lvl + 1))}%"
        if key == "bullet_speed":
            return f"Скорость снарядов: +{20 * lvl}% → +{20 * (lvl + 1)}%"
        if key == "base_hp":
            cur_hp = BASE_MAX_HP + build.max_base_hp_bonus()
            return f"HP базы: {cur_hp} → {cur_hp + BASE_HP_UPGRADE_AMOUNT}"
        if key == "damage":
            cur_dmg = build.base_damage
            next_dmg = build.damage_at_level(lvl + 1)
            return f"Урон: {cur_dmg} → {next_dmg}"
        if key == "fire_rate":
            cur_delay = build.shoot_delay()
            next_delay = max(24, round(cur_delay * 0.85))
            return f"Задержка: {cur_delay} → {next_delay} мс"
        if key == "spread":
            return f"В залпе: {build.projectile_count} → {build.projectile_count + 1} снар."
        if key == "turret":
            cur_t = build.levels.get("turret", 0)
            return f"Турелей: {cur_t} → {min(MAX_TURRETS, cur_t + 1)}"
        if key == "squad":
            cur_s = min(MAX_SQUAD_SOLDIERS, build.levels.get("squad", 0))
            return f"Бойцов на базе: {cur_s} → {min(MAX_SQUAD_SOLDIERS, cur_s + 1)}"
        if key == "repair":
            max_hp = self._base_max_hp_now
            heal = max(1, round(max_hp * BASE_REPAIR_FRACTION))
            if self._base_hp_now is not None:
                after = min(max_hp, self._base_hp_now + heal)
                return f"HP базы: {self._base_hp_now} → {after}"
            return f"+30% макс. HP (+{heal} HP)"
        return "Станет оружием уровня"

    def _level_caption(self, key: str, build: PlayerBuild) -> str:
        if key in ("minigun", "rocket"):
            return f"Сейчас: {WEAPON_NAMES[build.weapon]}"
        if key == "turret":
            return f"Турелей на базе: {build.levels.get('turret', 0)} / {MAX_TURRETS}"
        if key == "squad":
            lvl = min(MAX_SQUAD_SOLDIERS, build.levels.get("squad", 0))
            return f"Бойцов: {lvl} / {MAX_SQUAD_SOLDIERS}"
        if key == "repair":
            return f"Куплено ремонтов: {build.levels.get('repair', 0)}"
        return f"Куплено уровней: {build.levels.get(key, 0)}"
