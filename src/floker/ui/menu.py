"""Меню игры: главное меню, настройки, пауза и экран поражения."""

import pygame

from ..constants import (
    DEFAULT_DIFFICULTY,
    DIFFICULTIES,
    DIFFICULTY_ORDER,
    HEIGHT,
    RESOLUTIONS,
    TOTAL_WAVES,
    WIDTH,
)
from .fonts import draw_text
from .theme import draw_button, draw_keycap_hint, draw_panel

BUTTON_WIDTH = 440
BUTTON_HEIGHT = 50
BUTTON_STEP = 62

_ADJUSTABLE = ("difficulty", "resolution", "sfx_volume", "music_volume")

_DIFFICULTY_META = {
    "easy": ("Спокойный поток камней\nБольше времени на прицел", (95, 225, 150), 2, 1),
    "normal": ("Сбалансированный темп\nи растущий поток волн", (85, 185, 255), 3, 3),
    "hard": ("Быстрые астероиды\nи плотные волны", (255, 115, 95), 5, 5),
}


class Menu:
    """Управление пунктами меню с клавиатуры и мыши."""

    def __init__(self, on_ui_sound=None) -> None:
        self._on_ui_sound = on_ui_sound
        self.screen = "main"
        self.return_screen = "main"
        self.difficulty = DEFAULT_DIFFICULTY
        self.selected = 0
        self.final_score = 0
        self.completed_level = 1
        self.next_level: int | None = 2
        self.next_planet_name = ""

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
        if self.screen == "difficulty":
            title_y = max(30, int(h * 0.08))
            start_y = max(150, int(h * 0.25))
        if self.screen == "game_over":
            start_y = title_y + 178
        elif self.screen == "level_complete":
            start_y = title_y + 182
        return w, h, title_y, start_y

    def _item_rects(self) -> list[pygame.Rect]:
        if self.screen == "difficulty":
            cards, back = self._difficulty_rects()
            return [*cards, back]
        w, _, _, start_y = self._metrics()
        return [
            pygame.Rect(w // 2 - BUTTON_WIDTH // 2, start_y + i * BUTTON_STEP, BUTTON_WIDTH, BUTTON_HEIGHT)
            for i in range(len(self._items()))
        ]

    def _difficulty_rects(self) -> tuple[list[pygame.Rect], pygame.Rect]:
        w, h, _, start_y = self._metrics()
        cw = min(350, max(214, int(w * 0.255)))
        ch = min(272, max(228, int(h * 0.28)))
        gap = min(34, max(14, int(w * 0.02)))
        total_w = cw * 3 + gap * 2
        x0 = w // 2 - total_w // 2
        cards = [pygame.Rect(x0 + i * (cw + gap), start_y, cw, ch) for i in range(3)]
        bw = min(300, max(220, int(w * 0.24)))
        by = min(h - 102, cards[0].bottom + max(14, int(h * 0.022)))
        back = pygame.Rect(w // 2 - bw // 2, by, bw, 46)
        return cards, back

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

    def open_level_complete(
        self,
        level: int,
        score: int,
        next_level: int | None,
        next_planet_name: str = "",
    ) -> None:
        self.screen = "level_complete"
        self.completed_level = level
        self.final_score = score
        self.next_level = next_level
        self.next_planet_name = next_planet_name
        self.selected = 0

    def open_settings(self, return_to: str) -> None:
        self.return_screen = return_to
        self.screen = "settings"
        self.selected = 0

    def open_difficulty(self) -> None:
        self.screen = "difficulty"
        self.selected = DIFFICULTY_ORDER.index(self.difficulty)

    def _items(self) -> list[tuple[str, str]]:
        if self.screen == "difficulty":
            return [(key, DIFFICULTIES[key]["label"]) for key in DIFFICULTY_ORDER] + [("back_difficulty", "Назад")]
        if self.screen == "main":
            return [("start", "Начать игру"), ("settings", "Настройки"), ("quit", "Выход")]
        if self.screen == "settings":
            rw, rh = RESOLUTIONS[self.resolution_index]
            diff_label = DIFFICULTIES[self.difficulty]["label"]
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
        if self.screen == "level_complete":
            return [
                ("to_galaxy_map", "На карту галактики"),
                ("restart", "Пройти ещё раз"),
                ("main_menu", "Главное меню"),
                ("quit", "Выход"),
            ]
        return [("restart", "Играть снова"), ("main_menu", "Главное меню"), ("quit", "Выход")]

    def _click(self) -> None:
        if self._on_ui_sound is not None:
            self._on_ui_sound()

    def _activate_difficulty(self, index: int) -> str | None:
        if index == 3:
            self._click()
            self.open_main()
            return None
        self.difficulty = DIFFICULTY_ORDER[index]
        self._click()
        return f"difficulty:{self.difficulty}"

    def _handle_difficulty_event(self, event: pygame.event.Event) -> str | None:
        rects = self._item_rects()
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._click()
                self.open_main()
            elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                step = -1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1
                self.selected = (self.selected + step) % 3 if self.selected < 3 else (0 if step > 0 else 2)
                self._click()
            elif event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                self.selected = 3 if self.selected < 3 else DIFFICULTY_ORDER.index(self.difficulty)
                self._click()
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                return self._activate_difficulty(self.selected)
        elif event.type == pygame.MOUSEMOTION:
            for i, rect in enumerate(rects):
                if rect.collidepoint(event.pos):
                    self.selected = i
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(rects):
                if rect.collidepoint(event.pos):
                    self.selected = i
                    return self._activate_difficulty(i)
        return None

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if self.screen == "difficulty":
            return self._handle_difficulty_event(event)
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

    def _adjust(self, action: str, step: int) -> str | None:
        if action == "difficulty":
            idx = DIFFICULTY_ORDER.index(self.difficulty)
            self.difficulty = DIFFICULTY_ORDER[(idx + step) % len(DIFFICULTY_ORDER)]
            self._click()
            return "difficulty_changed"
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

        if self.screen == "difficulty":
            self._draw_difficulty(surface, title_y)
            return

        if self.screen in ("pause", "game_over", "level_complete"):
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

        if self.screen == "level_complete":
            draw_text(surface, "УРОВЕНЬ ПРОЙДЕН", (w // 2, title_y), 50, family="title", bold=True,
                      gradient=((225, 255, 235), (65, 225, 145)), glow=(40, 170, 100), spacing=2, anchor="midtop")
            draw_text(surface, f"Уровень {self.completed_level}: все {TOTAL_WAVES} волн пройдены!", (w // 2, title_y + 76),
                      23, (215, 240, 255), bold=True, shadow=True, anchor="midtop")
            if self.next_level is not None:
                msg = f"Открыта новая планета: Уровень {self.next_level} — «{self.next_planet_name}»!"
            else:
                msg = "Все 10 планет открыты — кампания галактики завершена!"
            draw_text(surface, msg, (w // 2, title_y + 114), 20, (120, 245, 165), bold=True, shadow=True, anchor="midtop")
        elif self.screen == "game_over":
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
            accent = (95, 185, 255) if action in ("start", "resume", "restart", "to_galaxy_map") else (85, 130, 205)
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
                surface, [("WASD", "движение"), ("Shift", "рывок"), ("ЛКМ", "огонь"), ("Esc", "пауза")], w // 2, foot_y + 38, size=15,
            )

    def _draw_difficulty_badge_icon(self, surface: pygame.Surface, key: str, center: tuple[int, int], color: tuple) -> None:
        cx, cy = center
        if key == "easy":
            pts = [(cx, cy - 22), (cx + 20, cy - 13), (cx + 16, cy + 10), (cx, cy + 24), (cx - 16, cy + 10), (cx - 20, cy - 13)]
            pygame.draw.polygon(surface, (18, 48, 44), pts)
            pygame.draw.polygon(surface, color, pts, width=3)
            pygame.draw.lines(surface, color, False, [(cx - 8, cy), (cx - 2, cy + 7), (cx + 10, cy - 7)], 3)
        elif key == "normal":
            pygame.draw.circle(surface, color, (cx, cy), 20, width=3)
            pygame.draw.circle(surface, color, (cx, cy), 5, width=2)
            pygame.draw.line(surface, color, (cx - 26, cy), (cx - 12, cy), 3)
            pygame.draw.line(surface, color, (cx + 12, cy), (cx + 26, cy), 3)
            pygame.draw.line(surface, color, (cx, cy - 26), (cx, cy - 12), 3)
            pygame.draw.line(surface, color, (cx, cy + 12), (cx, cy + 26), 3)
        else:
            pts = [(cx, cy - 23), (cx + 25, cy + 20), (cx - 25, cy + 20)]
            pygame.draw.polygon(surface, (52, 22, 26), pts)
            pygame.draw.polygon(surface, color, pts, width=3)
            pygame.draw.line(surface, color, (cx, cy - 9), (cx, cy + 7), 4)
            pygame.draw.circle(surface, color, (cx, cy + 14), 2)

    def _draw_difficulty(self, surface: pygame.Surface, title_y: int) -> None:
        w, h = surface.get_size()
        cards, back_rect = self._difficulty_rects()
        mouse_pos = pygame.mouse.get_pos()

        from ..sprites import make_glow_texture

        halo = pygame.transform.smoothscale(make_glow_texture(140, (35, 105, 255)), (640, 250))
        surface.blit(halo, halo.get_rect(center=(w // 2, title_y + 30)), special_flags=pygame.BLEND_RGB_ADD)

        draw_text(surface, "ВЫБОР СЛОЖНОСТИ", (w // 2, title_y), 46, family="title", bold=True,
                  gradient=((232, 249, 255), (75, 155, 255)), glow=(45, 125, 235), spacing=2, anchor="midtop")
        draw_text(surface, "Сохраним ваш выбор. Сменить сложность позже можно в настройках.",
                  (w // 2, title_y + 62), 18, (185, 205, 232), anchor="midtop")

        for i, (key, rect) in enumerate(zip(DIFFICULTY_ORDER, cards)):
            label, color, speed_lv, density_lv = _DIFFICULTY_META[key]
            desc = DIFFICULTIES[key]["label"]
            hovered = i == self.selected or rect.collidepoint(mouse_pos)
            draw_panel(surface, rect, accent=color if hovered else tuple(round(c * 0.65) for c in color),
                       alpha=242 if hovered else 226, radius=18)
            if hovered:
                pygame.draw.line(surface, color, (rect.left + 26, rect.top + 2), (rect.right - 26, rect.top + 2), 3)

            icon_c = (rect.centerx, rect.top + 44)
            pygame.draw.circle(surface, (14, 24, 40), icon_c, 29)
            pygame.draw.circle(surface, color, icon_c, 29, width=2)
            self._draw_difficulty_badge_icon(surface, key, icon_c, color)

            draw_text(surface, desc, (rect.centerx, rect.top + 78), 26, color=(240, 247, 255), bold=True, anchor="midtop")

            # Две короткие строки, подгоняемые по реальной ширине карточки
            from .fonts import text_width

            ly = rect.top + 110
            for line in label.split("\n")[:2]:
                dsize = 16 if rect.width >= 260 else 15
                while dsize > 12 and text_width(line, dsize) > rect.width - 26:
                    dsize -= 1
                draw_text(surface, line, (rect.centerx, ly), dsize, (196, 212, 235), anchor="midtop")
                ly += 21

            pygame.draw.line(surface, (58, 76, 108), (rect.left + 20, rect.bottom - 67),
                             (rect.right - 20, rect.bottom - 67), 1)
            for row_idx, (stat_label, val) in enumerate((("Скорость", speed_lv), ("Плотность", density_lv))):
                sy = rect.bottom - 50 + row_idx * 22
                draw_text(surface, stat_label, (rect.left + 22, sy), 14, (165, 188, 220), bold=True, anchor="midleft")
                bx = rect.right - 22 - 5 * 17
                for seg in range(5):
                    c = color if seg < val else (42, 55, 78)
                    pygame.draw.rect(surface, c, (bx + seg * 17, sy - 5, 12, 10), border_radius=3)

        draw_button(surface, back_rect, "Назад в меню", accent=(95, 145, 205),
                    hover=back_rect.collidepoint(mouse_pos) or self.selected == 3, size=20)
        draw_keycap_hint(surface, [("A/D", "выбор"), ("Enter", "подтвердить"), ("Esc", "назад")],
                         w // 2, min(h - 28, back_rect.bottom + 30), size=15)
