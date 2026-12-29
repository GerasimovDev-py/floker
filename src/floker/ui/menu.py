"""Меню игры: главное меню, настройки, пауза и экран поражения."""

import random

import pygame

from ..constants import (
    DEFAULT_DIFFICULTY,
    DIFFICULTIES,
    DIFFICULTY_ORDER,
    DARK_GRAY,
    GRAY,
    HEIGHT,
    RESOLUTIONS,
    WIDTH,
)
from .fonts import draw_text

BUTTON_WIDTH = 440
BUTTON_HEIGHT = 48
BUTTON_STEP = 60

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

        # Настройки
        self.resolution_index = (
            RESOLUTIONS.index((WIDTH, HEIGHT)) if (WIDTH, HEIGHT) in RESOLUTIONS else 0
        )
        self.sfx_volume = 70
        self.music_volume = 50

        self._overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self._stars: list[tuple[int, int, int]] = []
        self._star_size: tuple[int, int] = (0, 0)

    def _ensure_background(self, w: int, h: int) -> None:
        if self._star_size != (w, h):
            self._star_size = (w, h)
            self._overlay = pygame.Surface((w, h), pygame.SRCALPHA)
            self._stars = [
                (random.randint(0, w), random.randint(0, h), random.choice((1, 1, 2)))
                for _ in range(max(60, w * h // 14000))
            ]

    def _metrics(self) -> tuple[int, int, int, int]:
        disp = pygame.display.get_surface()
        w, h = disp.get_size() if disp else (WIDTH, HEIGHT)
        title_y = max(50, int(h * 0.12))
        ratio = 0.34 if self.screen == "settings" else 0.42
        start_y = max(205, int(h * ratio))
        return w, h, title_y, start_y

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
            return [
                ("start", "Начать игру"),
                ("settings", "Настройки"),
                ("quit", "Выход"),
            ]
        if self.screen == "settings":
            diff_label = DIFFICULTIES[self.difficulty]["label"]
            rw, rh = RESOLUTIONS[self.resolution_index]
            return [
                ("difficulty", f"Сложность: {diff_label}  (< >)"),
                ("resolution", f"Разрешение: {rw} × {rh}  (< >)"),
                ("sfx_volume", f"Звуки игры: {self.sfx_volume}%  (< >)"),
                ("music_volume", f"Музыка: {self.music_volume}%  (< >)"),
                ("back", "Назад"),
            ]
        if self.screen == "pause":
            return [
                ("resume", "Продолжить"),
                ("settings", "Настройки"),
                ("main_menu", "Главное меню"),
                ("quit", "Выход"),
            ]
        return [
            ("restart", "Играть снова"),
            ("main_menu", "Главное меню"),
            ("quit", "Выход"),
        ]

    def _item_rects(self) -> list[pygame.Rect]:
        w, _, _, start_y = self._metrics()
        return [
            pygame.Rect(w // 2 - BUTTON_WIDTH // 2, start_y + i * BUTTON_STEP, BUTTON_WIDTH, BUTTON_HEIGHT)
            for i in range(len(self._items()))
        ]

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Обрабатывает событие меню. Возвращает команду для Game или None."""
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
                        return self._adjust(action, 1)
                    return self._activate(action)
        return None

    def _cycle_difficulty(self, step: int) -> None:
        idx = DIFFICULTY_ORDER.index(self.difficulty)
        self.difficulty = DIFFICULTY_ORDER[(idx + step) % len(DIFFICULTY_ORDER)]

    def _click(self) -> None:
        if self._on_ui_sound is not None:
            self._on_ui_sound()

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
            # Для громкости эффектов звучит сам мягкий выстрел как предпрослушка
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

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        self._ensure_background(w, h)
        _, _, title_y, _ = self._metrics()

        if self.screen in ("pause", "game_over"):
            self._overlay.fill((0, 0, 0, 190))
            surface.blit(self._overlay, (0, 0))
        else:
            surface.fill((10, 12, 24))
            for x, y, size in self._stars:
                pygame.draw.circle(surface, GRAY, (x, y), size)

        titles = {
            "main": ("FLOKER", True),
            "settings": ("НАСТРОЙКИ", False),
            "pause": ("ПАУЗА", False),
            "game_over": ("ИГРА ОКОНЧЕНА", False),
        }
        text, is_logo = titles[self.screen]
        if self.screen == "game_over":
            draw_text(
                surface, text, (w // 2, title_y), 48, family="title", bold=True,
                gradient=((255, 225, 190), (255, 115, 65)), glow=(210, 80, 40), spacing=2, anchor="midtop",
            )
            draw_text(
                surface, f"Итоговый счёт: {self.final_score}", (w // 2, title_y + 88),
                28, (240, 245, 255), bold=True, shadow=True, anchor="midtop",
            )
        else:
            draw_text(
                surface, text, (w // 2, title_y), 70 if is_logo else 48,
                family="title", bold=True,
                gradient=((225, 248, 255), (65, 145, 255)), glow=(50, 140, 255),
                spacing=4 if is_logo else 2, anchor="midtop",
            )

        mouse_pos = pygame.mouse.get_pos()
        for i, ((_, label), rect) in enumerate(zip(self._items(), self._item_rects())):
            is_selected = i == self.selected or rect.collidepoint(mouse_pos)
            pygame.draw.rect(surface, (52, 70, 102) if is_selected else DARK_GRAY, rect, border_radius=12)
            pygame.draw.rect(
                surface, (95, 175, 255) if is_selected else (90, 105, 130), rect, width=2, border_radius=12
            )
            draw_text(
                surface, label, rect.center, 23,
                (255, 255, 255) if is_selected else (195, 205, 220),
                bold=is_selected, shadow=True, anchor="center",
            )

        draw_text(
            surface,
            "Стрелки / WASD — выбор, ← → — настройка, Enter — выбор, мышь — клик",
            (w // 2, h - 72), 19, (150, 165, 190), shadow=False, anchor="midtop",
        )
        if self.screen == "main":
            draw_text(
                surface,
                "В игре: WASD — движение, ЛКМ — огонь в курсор, Esc — пауза",
                (w // 2, h - 42), 19, (175, 190, 215), shadow=False, anchor="midtop",
            )
