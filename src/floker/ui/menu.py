"""Меню игры: главное меню, настройки, пауза и экран поражения."""

import pygame

from ..constants import (
    DEFAULT_DIFFICULTY,
    DIFFICULTIES,
    DIFFICULTY_ORDER,
    HEIGHT,
    RESOLUTIONS,
    TOTAL_LEVELS,
    TOTAL_WAVES,
    WIDTH,
)
from ..systems.keybinds import ACTION_ORDER, ACTION_TITLES, KEYBIND_SECTIONS, KeyBindings
from .fonts import draw_text, text_width
from .theme import draw_button, draw_keycap_hint, draw_panel

BUTTON_WIDTH = 440
BUTTON_HEIGHT = 50
BUTTON_STEP = 62

_ADJUSTABLE = ("difficulty", "resolution", "fullscreen", "sfx_volume", "music_volume")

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
        self.fullscreen = False
        self.keybinds = KeyBindings()
        self.listening_action: str | None = None
        self.sfx_volume = 70
        self.music_volume = 50

        self._overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self._overlay_size = (WIDTH, HEIGHT)

    def _metrics(self) -> tuple[int, int, int, int]:
        disp = pygame.display.get_surface()
        w, h = disp.get_size() if disp else (WIDTH, HEIGHT)
        title_y = max(44, int(h * 0.1))
        ratio = 0.27 if self.screen == "settings" else 0.40
        start_y = max(155, int(h * ratio)) if self.screen == "settings" else max(195, int(h * ratio))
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
        row_h, step = self._button_row_metrics()
        return [
            pygame.Rect(w // 2 - BUTTON_WIDTH // 2, start_y + i * step, BUTTON_WIDTH, row_h)
            for i in range(len(self._items()))
        ]

    def _button_row_metrics(self) -> tuple[int, int]:
        """Высота строки и шаг кнопок: подстраиваются под окно, но между кнопками всегда остаётся зазор >= 4 px."""
        n = len(self._items())
        if n <= 1:
            return BUTTON_HEIGHT, BUTTON_STEP
        _, h, _, start_y = self._metrics()
        # Запас снизу под панель (28), подпись-подсказку и отступ до нижнего края экрана
        span = max(100, (h - 142) - start_y)
        gap = 4
        row_h = int(min(BUTTON_HEIGHT, max(30, (span - (n - 1) * gap) // n)))
        step = min(BUTTON_STEP, max(row_h + gap, int(span // n)))
        return row_h, step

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
                ("fullscreen", f"Экран: {'Полноэкранный' if self.fullscreen else 'Оконный'}"),
                ("sfx_volume", f"Звуки игры: {self.sfx_volume}%"),
                ("music_volume", f"Музыка: {self.music_volume}%"),
                ("keybinds", "Назначение клавиш"),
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
        if self.screen == "keybinds":
            return self._handle_keybinds_event(event)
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
        if action == "fullscreen":
            self.fullscreen = not self.fullscreen
            self._click()
            return "fullscreen_changed"
        if action == "sfx_volume":
            self.sfx_volume = (self.sfx_volume + step * 10) % 110
            return "sfx_volume_changed"
        if action == "music_volume":
            self.music_volume = (self.music_volume + step * 10) % 110
            self._click()
            return "music_volume_changed"
        return None

    def open_keybinds(self, return_to: str = "settings") -> None:
        self._keybinds_origin = self.screen if self.screen in ("settings", "main", "pause") else return_to
        if self.screen == "keybinds":
            self._keybinds_origin = return_to if return_to != "keybinds" else "settings"
        self.screen = "keybinds"
        self.listening_action = None
        self.selected = 0

    def _close_keybinds(self) -> None:
        self.listening_action = None
        self.screen = getattr(self, "_keybinds_origin", "settings")
        actions = [a for a, _ in self._items()]
        self.selected = actions.index("keybinds") if "keybinds" in actions else 0
        self._click()

    def _keybinds_layout(
        self, w: int, h: int
    ) -> tuple[list[pygame.Rect], list[pygame.Rect], pygame.Rect, pygame.Rect, dict]:
        title_size = 40 if h >= 800 else 28
        title_top = max(12, int(h * 0.025))
        sub_size = 16 if w >= 1100 and h >= 800 else 13
        sub_y = title_top + title_size + 10

        panel_top = sub_y + sub_size + 14
        headers_y = panel_top + 10
        hdr_h = 22
        start_y = headers_y + hdr_h + 6

        gap_x = min(34, max(14, int(w * 0.02)))
        card_w = min(580, max(290, (w - int(w * 0.07) - gap_x) // 2))
        total_w = card_w * 2 + gap_x
        x0 = (w - total_w) // 2

        n_col = len(ACTION_ORDER) // 2  # 7 действий слева (бой), 7 справа (магазин)
        btn_h = min(44, max(36, int(h * 0.068)))
        # Оставляем снизу место под нижние кнопки, отступы панели и строку подсказок в пределах окна
        rows_budget = max(150, (h - 124) - start_y)
        vgap = 6 if rows_budget >= 310 else 4
        row_h = int(min(48, max(32, (rows_budget - (n_col - 1) * vgap) // n_col)))
        step = row_h + vgap

        rows: list[pygame.Rect] = []
        bind_rects: list[pygame.Rect] = []
        for i in range(len(ACTION_ORDER)):
            col, r = divmod(i, n_col)
            rx = x0 + col * (card_w + gap_x)
            ry = start_y + r * step
            row_rect = pygame.Rect(rx, ry, card_w, row_h)
            bw = min(200, max(126, int(card_w * 0.42)))
            bind_rect = pygame.Rect(row_rect.right - bw - 8, row_rect.y + 4, bw, row_h - 8)
            rows.append(row_rect)
            bind_rects.append(bind_rect)

        last_row_bottom = start_y + (n_col - 1) * step + row_h
        btn_y = last_row_bottom + 12
        panel_bottom = btn_y + btn_h + 12
        foot_y = panel_bottom + 20

        bw_bottom = min(300, max(210, int(card_w * 0.68)))
        reset_rect = pygame.Rect(w // 2 - bw_bottom - gap_x // 2, btn_y, bw_bottom, btn_h)
        back_rect = pygame.Rect(w // 2 + gap_x // 2, btn_y, bw_bottom, btn_h)
        meta = {
            "title_top": title_top, "title_size": title_size, "sub_y": sub_y, "sub_size": sub_size,
            "panel_top": panel_top, "panel_bottom": panel_bottom, "foot_y": foot_y,
            "headers_y": headers_y, "start_y": start_y,
            "x0": x0, "card_w": card_w, "gap_x": gap_x, "col_gap": card_w + gap_x,
            "n_col": n_col, "btn_h": btn_h,
        }
        return rows, bind_rects, reset_rect, back_rect, meta

    def _handle_keybinds_event(self, event: pygame.event.Event) -> str | None:
        disp = pygame.display.get_surface()
        w, h = disp.get_size() if disp else (WIDTH, HEIGHT)
        rows, bind_rects, reset_rect, back_rect, _ = self._keybinds_layout(w, h)

        if self.listening_action is not None:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.listening_action = None
                    self._click()
                    return None
                self.keybinds.bind(self.listening_action, event.key)
                self.listening_action = None
                self._click()
                return "keybinds_changed"
            if event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 2, 3):
                if reset_rect.collidepoint(event.pos) or back_rect.collidepoint(event.pos):
                    self.listening_action = None
                    self._click()
                    return None
                # Назначаем кнопку мыши (ЛКМ/СКМ/ПКМ) выбранному действию
                self.keybinds.bind(self.listening_action, -event.button)
                self.listening_action = None
                self._click()
                return "keybinds_changed"
            return None

        if event.type == pygame.KEYDOWN:
            n_col = len(ACTION_ORDER) // 2
            if event.key in (pygame.K_UP, pygame.K_w):
                self.selected = (self.selected - 1) % len(rows)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.selected = (self.selected + 1) % len(rows)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self.selected = (self.selected - n_col) % len(rows)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.selected = (self.selected + n_col) % len(rows)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.listening_action = ACTION_ORDER[self.selected]
                self._click()
            elif event.key == pygame.K_ESCAPE:
                self._close_keybinds()
            return None

        if event.type == pygame.MOUSEMOTION:
            for i, r in enumerate(rows):
                if r.collidepoint(event.pos):
                    self.selected = i
                    break
            return None

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if reset_rect.collidepoint(event.pos):
                self.keybinds.reset_defaults()
                self.listening_action = None
                self._click()
                return "keybinds_changed"
            if back_rect.collidepoint(event.pos):
                self._close_keybinds()
                return None
            for i, r in enumerate(rows):
                if r.collidepoint(event.pos):
                    self.selected = i
                    self.listening_action = ACTION_ORDER[i]
                    self._click()
                    return None
        return None

    def _activate(self, action: str) -> str | None:
        self._click()
        if action == "settings":
            self.open_settings(self.screen)
            return None
        if action == "keybinds":
            self.open_keybinds(self.screen)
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
        if self.screen == "keybinds":
            self._draw_keybinds(surface, title_y)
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
                msg = f"Все {TOTAL_LEVELS} планеты открыты — кампания галактики завершена!"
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

        foot_y = min(h - 26, panel_rect.bottom + 30)
        hints = [("W/S", "выбор"), ("A/D", "изменить"), ("Esc", "назад")] if self.screen == "settings" else [("W/S", "выбор"), ("Enter", "войти"), ("Мышь", "клик")]
        draw_keycap_hint(surface, hints, w // 2, foot_y, size=16)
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

    def _draw_keybinds(self, surface: pygame.Surface, title_y: int) -> None:
        w, h = surface.get_size()
        rows, bind_rects, reset_rect, back_rect, meta = self._keybinds_layout(w, h)
        mouse_pos = pygame.mouse.get_pos()

        panel = pygame.Rect(
            meta["x0"] - 22, meta["panel_top"],
            meta["card_w"] * 2 + meta["gap_x"] + 44, meta["panel_bottom"] - meta["panel_top"],
        )
        draw_panel(surface, panel, accent=(85, 165, 255), alpha=232, radius=20)

        draw_text(surface, "НАЗНАЧЕНИЕ КЛАВИШ", (w // 2, meta["title_top"]), meta["title_size"], family="title", bold=True,
                  gradient=((225, 248, 255), (65, 145, 255)), glow=(50, 140, 255), spacing=2, anchor="midtop")
        sub = "Нажмите на строку, затем клавишу или кнопку мыши. Esc при вводе — отмена."
        draw_text(surface, sub, (w // 2, meta["sub_y"]), meta["sub_size"], (175, 198, 230), anchor="midtop", shadow=False)

        for sec_idx, (sec_title, _) in enumerate(KEYBIND_SECTIONS):
            cx_left = meta["x0"] + sec_idx * meta["col_gap"]
            draw_text(surface, sec_title, (cx_left + 12, meta["headers_y"]), 17 if w >= 1100 and h >= 800 else 15,
                      (125, 215, 255), bold=True, anchor="topleft", shadow=False)

        n_col = meta["n_col"]
        for i, action in enumerate(ACTION_ORDER):
            col, r = divmod(i, n_col)
            row_rect = pygame.Rect(
                meta["x0"] + col * meta["col_gap"],
                rows[i].y, meta["card_w"], rows[i].height,
            )
            bind_rect = bind_rects[i]
            is_listening = self.listening_action == action
            hovered = row_rect.collidepoint(mouse_pos) or i == self.selected
            accent = (255, 185, 75) if is_listening else ((95, 205, 255) if hovered else (75, 120, 185))
            draw_panel(surface, row_rect, accent=accent, alpha=246 if is_listening else 235, radius=10, brackets=False)

            title_txt = ACTION_TITLES.get(action, action)
            max_label_w = max(40, bind_rect.left - row_rect.left - 22)
            lsz = 17 if row_rect.height >= 44 else 15
            while lsz > 11 and text_width(title_txt, lsz, bold=True) > max_label_w:
                lsz -= 1
            draw_text(surface, title_txt, (row_rect.left + 12, row_rect.centery), lsz,
                      (235, 244, 255), bold=True, anchor="midleft", shadow=False)

            if is_listening:
                b_label = "Нажмите..."
            else:
                b_label = self.keybinds.label(action, sep=" / ")
            bsz = 15 if row_rect.height < 44 else 16
            while bsz > 10 and text_width(b_label, bsz, bold=True) > bind_rect.width - 14:
                bsz -= 1
            draw_button(
                surface, bind_rect, b_label,
                accent=(255, 185, 75) if is_listening else (95, 165, 235),
                hover=is_listening or hovered, enabled=True, size=bsz,
            )

        draw_button(surface, reset_rect, "По умолчанию", accent=(220, 165, 85),
                    hover=reset_rect.collidepoint(mouse_pos), size=19 if w >= 1100 else 17)
        draw_button(surface, back_rect, "Назад", accent=(95, 175, 255),
                    hover=back_rect.collidepoint(mouse_pos), size=20 if w >= 1100 else 18)
        draw_keycap_hint(surface, [("W/S", "строка"), ("Enter", "назначить"), ("Esc", "назад")],
                         w // 2, meta["foot_y"], size=13 if w < 1000 else 14)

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
