"""Магазин постоянных улучшений с рероллами и банком (+5% бонуса)."""

import pygame

from ..constants import (
    BANK_DEPOSIT_BONUS,
    MAX_TURRETS,
    REROLL_BASE_COST,
    REROLL_STEP_COST,
    WEAPON_NAMES,
)
from ..systems.build import PlayerBuild
from ..systems.upgrades import UPGRADE_INFO, get_upgrade_cost
from .fonts import draw_text
from .icons import draw_coin, draw_item_icon
from .theme import CATEGORY_COLORS, draw_button, draw_keycap_hint, draw_panel


def _wrap_text(text: str, max_chars: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        cur = ""
        for w in words:
            cand = f"{cur} {w}".strip()
            if len(cand) <= max_chars or not cur:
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
        self.rerolls_done = 0

    def open(self, wave_number: int, choices: list[str]) -> None:
        self.wave_number = wave_number
        self.choices = list(choices)
        self.bought.clear()
        self.hovered = None
        self.rerolls_done = 0

    def replace_choices(self, choices: list[str]) -> None:
        self.choices = list(choices)
        self.bought.clear()
        self.rerolls_done += 1

    @property
    def reroll_cost(self) -> int:
        return REROLL_BASE_COST + REROLL_STEP_COST * self.rerolls_done

    def mark_bought(self, index: int) -> None:
        if 0 <= index < len(self.choices):
            self.bought.add(self.choices[index])

    def _layout(
        self, w: int, h: int
    ) -> tuple[list[pygame.Rect], pygame.Rect, pygame.Rect, pygame.Rect, int]:
        cw = min(350, max(206, int(w * 0.265)))
        ch = min(400, max(240, int(h * 0.44)))
        gap = min(34, max(12, int(w * 0.025)))
        total_w = cw * 3 + gap * 2
        start_x = (w - total_w) // 2
        card_y = max(118, int(h * 0.21))
        cards = [pygame.Rect(start_x + i * (cw + gap), card_y, cw, ch) for i in range(3)]

        btn_y = card_y + ch + max(14, int(h * 0.02))
        btn_h = min(54, max(40, int(h * 0.062)))
        bw = min(370, max(212, int(w * 0.27)))
        gap_b = min(24, max(12, int(w * 0.018)))
        total_bw = bw * 3 + gap_b * 2
        bx = (w - total_bw) // 2
        reroll_rect = pygame.Rect(bx, btn_y, bw, btn_h)
        bank_rect = pygame.Rect(bx + bw + gap_b, btn_y, bw, btn_h)
        next_rect = pygame.Rect(bx + 2 * (bw + gap_b), btn_y, bw, btn_h)

        bonus_y = btn_y + btn_h + 4
        footer_y = bonus_y + 32
        return cards, reroll_rect, bank_rect, next_rect, max(footer_y, bonus_y + 26)

    def handle_event(self, event: pygame.event.Event, w: int, h: int) -> str | None:
        cards, reroll_rect, bank_rect, next_rect, _ = self._layout(w, h)
        if event.type == pygame.KEYDOWN:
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
            if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE, pygame.K_KP_ENTER):
                return "next"
        elif event.type == pygame.MOUSEMOTION:
            self.hovered = None
            for i, r in enumerate(cards):
                if r.collidepoint(event.pos):
                    self.hovered = i
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if reroll_rect.collidepoint(event.pos):
                return "reroll"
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
    ) -> None:
        w, h = surface.get_size()
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((5, 10, 24, 230))
        surface.blit(overlay, (0, 0))

        cards, reroll_rect, bank_rect, next_rect, footer_y = self._layout(w, h)
        mouse_pos = pygame.mouse.get_pos()

        draw_text(
            surface, f"Волна {self.wave_number} пройдена!", (w // 2, 16), 42,
            family="title", bold=True, gradient=((255, 246, 205), (255, 175, 65)),
            glow=(210, 135, 35), spacing=1, anchor="midtop",
        )
        draw_text(
            surface, "Небо чистое — выберите постоянные улучшения или отложите валюту в банк",
            (w // 2, 68), 18, (180, 198, 225), anchor="midtop",
        )

        # Панель валют сверху
        cred_chip = pygame.Rect(w // 2 - 290, 100, 280, 34)
        bank_chip = pygame.Rect(w // 2 + 10, 100, 280, 34)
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

            accent = (100, 235, 145) if is_bought else (cat_col if can_afford else (105, 115, 135))
            draw_panel(surface, rect, accent=accent, alpha=246 if hovered else 236, radius=16)

            # Иконка в светящемся круге
            badge_c = (rect.centerx, rect.top + 42)
            pygame.draw.circle(surface, cat_col, badge_c, 31)
            pygame.draw.circle(surface, (20, 30, 50), badge_c, 28)
            draw_item_icon(surface, key, badge_c, 44)

            title, _ = UPGRADE_INFO[key]
            draw_text(surface, title, (rect.centerx, rect.top + 82), 22, (242, 248, 255), bold=True, anchor="midtop")

            max_chars = max(18, int((rect.width - 26) / 10.2))
            y = rect.top + 116
            for line in _wrap_text(UPGRADE_INFO[key][1], max_chars)[:4]:
                draw_text(surface, line, (rect.centerx, y), 18, (190, 205, 228), anchor="midtop")
                y += 24

            draw_text(surface, self._level_caption(key, build), (rect.centerx, rect.bottom - 66), 17, (155, 175, 210), anchor="midtop")

            # Плашка цены
            chip = pygame.Rect(rect.centerx - 95, rect.bottom - 44, 190, 32)
            if is_bought:
                pygame.draw.rect(surface, (25, 85, 50), chip, border_radius=16)
                draw_text(surface, "КУПЛЕНО ✓", chip.center, 20, (120, 250, 160), bold=True, anchor="center")
            else:
                pygame.draw.rect(surface, (38, 34, 22) if can_afford else (48, 24, 28), chip, border_radius=16)
                draw_coin(surface, (chip.left + 20, chip.centery), 9)
                draw_text(surface, f"{cost} кред.", (chip.left + 36, chip.centery), 20,
                          (255, 225, 110) if can_afford else (245, 120, 120), bold=True, anchor="midleft")

            draw_text(surface, f"[{i + 1}]", (rect.left + 14, rect.top + 10), 18, (145, 170, 210), bold=True)

        # Кнопки: Реролл | Сохранить в банк | Следующая волна
        reroll_ok = credits >= self.reroll_cost
        draw_button(
            surface, reroll_rect, f"Реролл ({self.reroll_cost})", accent=CATEGORY_COLORS["reroll"],
            hover=reroll_rect.collidepoint(mouse_pos) and reroll_ok, enabled=reroll_ok, size=20, icon_key="reroll",
        )
        bank_ok = credits > 0
        expected_bank = bank + credits + (max(1, round(credits * BANK_DEPOSIT_BONUS)) if credits > 0 else 0)
        draw_button(
            surface, bank_rect, f"Сохранить в банк" if credits == 0 else f"В банк: +{credits}",
            accent=CATEGORY_COLORS["bank"], hover=bank_rect.collidepoint(mouse_pos) and bank_ok,
            enabled=bank_ok, size=20, icon_key="bank",
        )
        draw_button(
            surface, next_rect, f"Волна {self.wave_number + 1} →", accent=(95, 175, 255),
            hover=next_rect.collidepoint(mouse_pos), enabled=True, size=22,
        )

        # Подпись про бонус +5% строго под кнопкой «Сохранить в банк»
        bonus_preview = max(1, round(credits * BANK_DEPOSIT_BONUS)) if credits > 0 else 0
        bonus_caption = (
            f"+5% бонус к банку (на счёт придёт +{credits + bonus_preview})"
            if credits > 0 else
            "+5% бонус к каждому пополнению банка"
        )
        draw_text(surface, bonus_caption, (bank_rect.centerx, bank_rect.bottom + 5), 16, (115, 248, 210), bold=True, anchor="midtop")
        draw_text(surface, f"Новые карты (R)", (reroll_rect.centerx, reroll_rect.bottom + 5), 15, (160, 180, 215), anchor="midtop")

        # Нижняя строка статуса или капов подсказок
        note_y = min(h - 22, max(footer_y, bank_rect.bottom + 44))
        note = status_note
        if note:
            col = (255, 215, 115) if ("Недостаточно" in note or "уже куплено" in note) else (165, 235, 255)
            draw_text(surface, note, (w // 2, note_y), 18, col, bold=True, shadow=True, anchor="midtop")
        else:
            draw_keycap_hint(
                surface,
                [("1/2/3", "купить"), ("R", "реролл"), ("B", "в банк"), ("Enter", "к волне")],
                w // 2, note_y + 8, size=15,
            )

    def _level_caption(self, key: str, build: PlayerBuild) -> str:
        if key in ("minigun", "rocket"):
            return f"Сейчас: {WEAPON_NAMES[build.weapon]}"
        if key == "turret":
            return f"Турелей на базе: {build.levels.get('turret', 0)} / {MAX_TURRETS}"
        return f"Куплено уровней: {build.levels.get(key, 0)}"
