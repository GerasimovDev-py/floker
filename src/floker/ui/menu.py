"""Меню игры: главное меню, настройки, пауза и экран поражения."""

import random

import pygame

from ..constants import (
    DEFAULT_DIFFICULTY,
    DIFFICULTIES,
    DIFFICULTY_ORDER,
    HEIGHT,
    RESOLUTIONS,
    WIDTH,
)
from .fonts import draw_text
from .theme import draw_button, draw_keycap_hint, draw_panel

BUTTON_WIDTH = 440
BUTTON_HEIGHT = 50
BUTTON_STEP = 62

_ADJUSTABLE = ("difficulty", "resolution", "sfx_volume", "music_volume")


class Menu:
    """Управление пунктами меню с клавиатуры и мыши."""

    def __init__(self, on_ui_sound=None) -> None:
        self._on_ui_sound = on_ui_sound
        self.screen = "main"
        self.return_screen = "main"
        self.difficulty = DEFAULT_DIFFICULTY
        self.selected = 0
        self.final_score = 0

        self.resolution_index = RESOLUTIONS.index((WIDTH, HEIGHT)) if (WIDTH, HEIGHT) in RESOLUTIONS else 0
        self.sfx_volume = 70
        self.music_volume = 50

        self._overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self._overlay_size = (WIDTH, HEIGHT)

    def _metrics(self) -> tuple[int, int, int, int]:
        disp = pygame.display.get_surface()
        w, h = disp.get_size() if disp else (WIDTH, HEIGHT)
        title_y = max(44, int(h * 0.1))
        ratio = 0.31 if self.screen == "settings" else 0.40
        start_y = max(195, int(h * ratio))
        if self.screen == "game_over":
            start_y = title_y + 178
        return w, h, title_y, start_y

    def _item_rects(self) -> list[pygame.Rect]:
        w, _, _, start_y = self._metrics()
        return [
            pygame.Rect(w // 2 - BUTTON_WIDTH // 2, start_y + i * BUTTON_STEP, BUTTON_WIDTH, BUTTON_HEIGHT)
            for i in range(len(self._items()))
        ]

    def open_main(self) -> None:
        self.screen = "main"
        self.selected = 0

    def open_pause(self) -> None:
        self.screen = "pause"
        self.selected = 0

    def open_game_over(self, score: int) -> None:
        self.screen = "game_over"
        self.final_score = score
        self.selected = 0

    def open_settings(self, return_to: str) -> None:
        self.return_screen = return_to
        self.screen = "settings"
        self.selected = 0

    def _items(self) -> list[tuple[str, str]]:
        if self.screen == "main":
            return [("start", "Начать игру"), ("settings", "Настройки"), ("quit", "Выход")]
        if self.screen == "settings":
            diff_label = DIFFICULTIES[self.difficulty]["label"]
            rw, rh = RESOLUTIONS[self.resolution_index]
            return [
                ("difficulty", f"Сложность: {diff_label}"),
                ("resolution", f"Разрешение: {rw} × {rh}"),
                ("sfx_volume", f"Звуки игры: {self.sfx_volume}%"),
                ("music_volume", f"Музыка: {self.music_volume}%"),
                ("back", "Назад"),
            ]
        if self.screen == "pause":
            return [
                ("resume", "Продолжить"),
                ("settings", "Настройки"),
                ("main_menu", "Главное меню"),
                ("quit", "Выход"),
            ]
        return [("restart", "Играть снова"), ("main_menu", "Главное меню"), ("quit", "Выход")]

    def _click(self) -> None:
        if self._on_ui_sound is not None:
            self._on_ui_sound()

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self.selected = (self.selected - 1) % len(self._items())
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.selected = (self.selected + 1) % len(self._items())
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
                action = self._items()[self.selected][0]
                if action in _ADJUSTABLE:
                    step = -1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1
                    return self._adjust(action, step)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                action = self._items()[self.selected][0]
                if action in _ADJUSTABLE:
                    return self._adjust(action, 1)
                return self._activate(action)
            elif event.key == pygame.K_ESCAPE:
                if self.screen == "settings":
                    self._click()
                    self.screen = self.return_screen
                    self.selected = 0
                elif self.screen == "pause":
                    self._click()
                    return "resume"
        elif event.type == pygame.MOUSEMOTION:
            for i, rect in enumerate(self._item_rects()):
                if rect.collidepoint(event.pos):
                    self.selected = i
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self._item_rects()):
                if rect.collidepoint(event.pos):
                    self.selected = i
                    action = self._items()[i][0]
                    if action in _ADJUSTABLE:
                        step = -1 if event.pos[0] < rect.centerx else 1
                        return self._adjust(action, step)
                    return self._activate(action)
        return None

    def _cycle_difficulty(self, step: int) -> None:
        idx = DIFFICULTY_ORDER.index(self.difficulty)
        self.difficulty = DIFFICULTY_ORDER[(idx + step) % len(DIFFICULTY_ORDER)]

    def _adjust(self, action: str, step: int) -> str | None:
        if action == "difficulty":
            self._cycle_difficulty(step)
            self._click()
            return None
        if action == "resolution":
            self.resolution_index = (self.resolution_index + step) % len(RESOLUTIONS)
            self._click()
            return "resolution_changed"
        if action == "sfx_volume":
            self.sfx_volume = (self.sfx_volume + step * 10) % 110
            return "sfx_volume_changed"
        if action == "music_volume":
            self.music_volume = (self.music_volume + step * 10) % 110
            self._click()
            return "music_volume_changed"
        return None

    def _activate(self, action: str) -> str | None:
        self._click()
        if action == "settings":
            self.open_settings(self.screen)
            return None
        if action == "back":
            self.screen = self.return_screen
            self.selected = 0
            return None
        return action

    def draw(self, surface: pygame.Surface, bank: int = 0) -> None:
        w, h = surface.get_size()
        if self._overlay_size != (w, h):
            self._overlay = pygame.Surface((w, h), pygame.SRCALPHA)
            self._overlay_size = (w, h)
        _, _, title_y, _ = self._metrics()

        if self.screen in ("pause", "game_over"):
            self._overlay.fill((4, 8, 20, 198))
            surface.blit(self._overlay, (0, 0))

        # Стеклянная панель под кнопки
        rects = self._item_rects()
        panel_rect = pygame.Rect(
            rects[0].left - 30, rects[0].top - 28,
            BUTTON_WIDTH + 60, (rects[-1].bottom - rects[0].top) + 56,
        )
        draw_panel(surface, panel_rect, accent=(85, 165, 255), alpha=225, radius=20)

        # Мягкое неоновое свечение за заголовком
        from ..sprites import make_glow_texture

        halo = pygame.transform.smoothscale(make_glow_texture(140, (35, 105, 255)), (560, 240))
        surface.blit(halo, halo.get_rect(center=(w // 2, title_y + 40)), special_flags=pygame.BLEND_RGB_ADD)

        if self.screen == "game_over":
            draw_text(surface, "ИГРА ОКОНЧЕНА", (w // 2, title_y), 50, family="title", bold=True,
                      gradient=((255, 225, 190), (255, 115, 65)), glow=(210, 80, 40), spacing=2, anchor="midtop")
            draw_text(surface, f"Добыто за забег: {self.final_score} кред.", (w // 2, title_y + 80),
                      25, (255, 220, 110), bold=True, shadow=True, anchor="midtop")
            draw_text(surface, f"В общем банке: {bank} кред. (банк сохраняется навсегда)", (w // 2, title_y + 116),
                      19, (130, 235, 225), shadow=True, anchor="midtop")
        elif self.screen == "settings":
            draw_text(surface, "НАСТРОЙКИ", (w // 2, title_y), 50, family="title", bold=True,
                      gradient=((225, 248, 255), (65, 145, 255)), glow=(50, 140, 255), spacing=3, anchor="midtop")
        elif self.screen == "pause":
            draw_text(surface, "ПАУЗА", (w // 2, title_y), 54, family="title", bold=True,
                      gradient=((225, 248, 255), (65, 145, 255)), glow=(50, 140, 255), spacing=4, anchor="midtop")
        else:
            draw_text(surface, "FLOKER", (w // 2, title_y - 10), 78, family="title", bold=True,
                      gradient=((235, 252, 255), (60, 140, 255)), glow=(55, 140, 255), spacing=5, anchor="midtop")
            draw_text(surface, "З А Щ И Т А   Г А Л А К Т И К И", (w // 2, title_y + 84), 18, (150, 192, 240),
                      bold=True, shadow=False, anchor="midtop")

        mouse_pos = pygame.mouse.get_pos()
        for i, ((action, label), rect) in enumerate(zip(self._items(), rects)):
            is_hover = i == self.selected or rect.collidepoint(mouse_pos)
            accent = (95, 185, 255) if action in ("start", "resume", "restart") else (85, 130, 205)
            if action == "quit":
                accent = (215, 95, 95)
            draw_button(surface, rect, label, accent=accent, hover=is_hover, size=22)

            if action in _ADJUSTABLE:
                arrow_bg = pygame.Rect(rect.left + 7, rect.top + 6, 42, rect.height - 12)
                arrow_bg_r = pygame.Rect(rect.right - 49, rect.top + 6, 42, rect.height - 12)
                left_hover = arrow_bg.collidepoint(mouse_pos)
                right_hover = arrow_bg_r.collidepoint(mouse_pos)
                pygame.draw.rect(surface, (48, 88, 145) if left_hover else (20, 28, 44), arrow_bg, border_radius=8)
                pygame.draw.rect(surface, (48, 88, 145) if right_hover else (20, 28, 44), arrow_bg_r, border_radius=8)
                draw_text(surface, "<", (arrow_bg.centerx, rect.centery), 28, bold=True,
                          color=(125, 215, 255) if left_hover else (175, 195, 225), anchor="center")
                draw_text(surface, ">", (arrow_bg_r.centerx, rect.centery), 28, bold=True,
                          color=(125, 215, 255) if right_hover else (175, 195, 225), anchor="center")

        foot_y = min(h - 54, panel_rect.bottom + 34)
        draw_keycap_hint(
            surface, [("W/S", "выбор"), ("Enter", "войти"), ("Мышь", "клик")], w // 2, foot_y, size=16,
        )
        if self.screen == "main":
            draw_keycap_hint(
                surface, [("WASD", "движение"), ("ЛКМ", "огонь"), ("Esc", "пауза")], w // 2, foot_y + 38, size=15,
            )
