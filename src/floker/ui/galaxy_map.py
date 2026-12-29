"""Глобальная карта галактики с 10 уровнями-планетами."""

import math
import random

import pygame

from .fonts import draw_text
from .theme import draw_button

# Относительные координаты планет на карте (извилистый маршрут через галактику)
_PLANET_LAYOUT = [
    (0.11, 0.56),
    (0.20, 0.32),
    (0.30, 0.62),
    (0.40, 0.36),
    (0.50, 0.68),
    (0.60, 0.32),
    (0.69, 0.60),
    (0.78, 0.33),
    (0.87, 0.62),
    (0.93, 0.34),
]

_PLANET_NAMES = [
    "Сектор Солнца",
    "Пояс Койпера",
    "Орион-Альфа",
    "Центавр",
    "Плеяды",
    "Сириус",
    "Вега",
    "Шлюз Андромеды",
    "Тёмная Пустота",
    "Ядро Галактики",
]

_PLANET_PALETTES = [
    ((40, 110, 220), (20, 50, 120), (140, 220, 255)),   # 1 — Земля-подобная
    ((140, 120, 110), (60, 50, 50), (210, 190, 170)),
    ((210, 120, 60), (95, 40, 25), (255, 185, 120)),
    ((170, 80, 200), (70, 25, 95), (235, 170, 255)),
    ((60, 185, 165), (20, 75, 70), (160, 255, 230)),
    ((90, 110, 235), (30, 40, 115), (165, 190, 255)),
    ((230, 195, 85), (105, 80, 25), (255, 235, 160)),
    ((205, 75, 95), (90, 25, 40), (255, 155, 170)),
    ((110, 100, 135), (35, 30, 48), (175, 165, 210)),
    ((240, 225, 170), (125, 90, 40), (255, 250, 220)),
]


def _draw_lock(surface: pygame.Surface, center: tuple[int, int]) -> None:
    cx, cy = center
    pygame.draw.rect(surface, (200, 205, 220), (cx - 8, cy - 2, 16, 13), border_radius=3)
    pygame.draw.arc(surface, (200, 205, 220), (cx - 6, cy - 12, 12, 14), 0, math.pi, 3)
    pygame.draw.circle(surface, (35, 40, 60), (cx, cy + 3), 2)


class GalaxyMap:
    """Экран выбора уровня на карте галактики."""

    def __init__(self) -> None:
        self.unlocked_levels = {1}
        self.selected_level = 1
        self.hover_idx: int | None = None
        self.notice = ""
        self.notice_until = 0
        self._stars = []
        self._bg_size = (0, 0)
        self._nebula_blue = None
        self._nebula_purple = None
        self._planet_sprites: list[pygame.Surface] = []
        self._back_rect = pygame.Rect(0, 0, 0, 0)

    def _build_assets(self, w: int, h: int) -> None:
        from ..sprites import make_glow_texture

        self._bg_size = (w, h)
        self._stars = [
            (random.randint(0, w), random.randint(0, h), random.choice((1, 1, 2, 3)))
            for _ in range(max(90, w * h // 9000))
        ]
        self._nebula_blue = pygame.transform.smoothscale(make_glow_texture(160, (35, 70, 180)), (w // 2, int(h * 0.7)))
        self._nebula_purple = pygame.transform.smoothscale(make_glow_texture(160, (105, 35, 150)), (int(w * 0.45), int(h * 0.65)))

        self._planet_sprites = []
        base_r = max(26, min(46, int(min(w, h) * 0.042)))
        for idx in range(10):
            self._planet_sprites.append(self._render_planet(base_r, _PLANET_PALETTES[idx], idx))

    @staticmethod
    def _render_planet(r: int, palette: tuple, seed: int) -> pygame.Surface:
        """Объёмная планета с освещением слева сверху и атмосферным ореолом."""
        size = r * 2 + 28
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        cx = cy = size // 2

        # Мягкая атмосфера
        from ..sprites import make_glow_texture

        glow = make_glow_texture(r + 16, palette[2])
        surf.blit(glow, glow.get_rect(center=(cx, cy)), special_flags=pygame.BLEND_RGB_ADD)

        # Сфера с радиальным градиентом
        light_c, dark_c, rim_c = palette
        for rr in range(r, 0, -1):
            t = 1 - rr / r  # 0 на краю, 1 в центре
            col = tuple(round(dark_c[i] + (light_c[i] - dark_c[i]) * (t ** 0.65)) for i in range(3))
            pygame.draw.circle(surf, col, (cx, cy), rr)

        # Полосы/материки (полупрозрачные мягкие пятна)
        rng = random.Random(seed * 97 + 5)
        overlay = pygame.Surface((size, size), pygame.SRCALPHA)
        for _ in range(5):
            ox = cx + rng.randint(-r // 2, r // 2)
            oy = cy + rng.randint(-r // 2, r // 2)
            rw = rng.randint(r // 4, r // 2)
            rh = max(3, rw // 2)
            pygame.draw.ellipse(overlay, (*rim_c, 55), (ox - rw, oy - rh, rw * 2, rh * 2))

        # Обрезка деталей по кругу планеты
        mask = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(mask, (255, 255, 255, 255), (cx, cy), r)
        overlay.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surf.blit(overlay, (0, 0))

        # Тень на правом нижнем крае
        shade = pygame.Surface((size, size), pygame.SRCALPHA)
        for k in range(6):
            a = 28 + k * 18
            pygame.draw.circle(shade, (5, 8, 22, a), (cx + r - k * 4, cy + r - k * 4), r - k * 2)
        shade.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surf.blit(shade, (0, 0))

        # Блик на левом верхнем крае
        pygame.draw.arc(surf, rim_c, (cx - r + 3, cy - r + 3, (r - 3) * 2, (r - 3) * 2), math.pi * 0.65, math.pi * 1.25, 3)
        return surf

    def _positions(self, w: int, h: int) -> list[tuple[int, int]]:
        top_margin = int(h * 0.22)
        map_h = int(h * 0.64)
        return [(int(rx * w), int(top_margin + ry * map_h)) for rx, ry in _PLANET_LAYOUT]

    def _radius(self, w: int, h: int) -> int:
        return max(26, min(46, int(min(w, h) * 0.042)))

    def handle_event(self, event: pygame.event.Event) -> str | None:
        w, h = pygame.display.get_surface().get_size()
        positions = self._positions(w, h)
        r = self._radius(w, h)

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "back"
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return "start_level_1"
            if event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                self.notice = "Доступен только Уровень 1 (остальные 9 секторов пока закрыты)"
                self.notice_until = pygame.time.get_ticks() + 2500
        elif event.type == pygame.MOUSEMOTION:
            self.hover_idx = None
            for i, (px, py) in enumerate(positions):
                if math.hypot(event.pos[0] - px, event.pos[1] - py) <= r + 18:
                    self.hover_idx = i
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._back_rect.collidepoint(event.pos):
                return "back"
            for i, (px, py) in enumerate(positions):
                if math.hypot(event.pos[0] - px, event.pos[1] - py) <= r + 18:
                    level = i + 1
                    if level in self.unlocked_levels:
                        self.selected_level = level
                        return "start_level_1"
                    self.notice = f"Сектор «{_PLANET_NAMES[i]}» (Уровень {level}) пока закрыт"
                    self.notice_until = pygame.time.get_ticks() + 2500
                    break
        return None

    def draw(self, surface: pygame.Surface, bank: int, difficulty_label: str = "") -> None:
        w, h = surface.get_size()
        if self._bg_size != (w, h) or not self._planet_sprites:
            self._build_assets(w, h)
        now = pygame.time.get_ticks()

        # Туманности поверх живого космического фона (рисуется в Game перед картой)
        surface.blit(self._nebula_blue, (int(w * 0.05), int(h * 0.2)), special_flags=pygame.BLEND_RGB_ADD)
        surface.blit(self._nebula_purple, (int(w * 0.5), int(h * 0.15)), special_flags=pygame.BLEND_RGB_ADD)

        # Верхняя панель
        draw_text(
            surface, "КАРТА ГАЛАКТИКИ", (w // 2, int(h * 0.05)), 52, family="title", bold=True,
            gradient=((225, 248, 255), (75, 150, 255)), glow=(50, 130, 240), spacing=3, anchor="midtop",
        )
        draw_text(
            surface, "Выберите открытый сектор. Уровни 2–10 находятся в разработке.",
            (w // 2, int(h * 0.05) + 72), 20, (175, 192, 220), shadow=True, anchor="midtop",
        )
        draw_text(
            surface, f"В общем банке: {bank} кред.", (w - 26, 24), 24, (130, 225, 255), bold=True, shadow=True, anchor="topright",
        )
        if difficulty_label:
            draw_text(
                surface, f"Сложность: {difficulty_label}", (26, 26), 20, (130, 220, 255), bold=True, anchor="topleft",
            )

        # Маршрут между планетами (пунктир)
        positions = self._positions(w, h)
        for i in range(len(positions) - 1):
            x1, y1 = positions[i]
            x2, y2 = positions[i + 1]
            dist = math.hypot(x2 - x1, y2 - y1)
            steps = max(2, int(dist / 14))
            for s in range(steps):
                t = s / steps
                px = round(x1 + (x2 - x1) * t)
                py = round(y1 + (y2 - y1) * t)
                col = (70, 140, 210) if i == 0 else (45, 60, 90)
                pygame.draw.circle(surface, col, (px, py), 2)

        # Планеты
        r = self._radius(w, h)
        for i, ((px, py), sprite) in enumerate(zip(positions, self._planet_sprites)):
            level = i + 1
            unlocked = level in self.unlocked_levels
            hovered = self.hover_idx == i
            sprite_y = py - sprite.get_height() // 2
            surface.blit(sprite, (px - sprite.get_width() // 2, sprite_y))

            if unlocked:
                pulse = r + 10 + round(4 * math.sin(now * 0.004))
                pygame.draw.circle(surface, (100, 225, 255) if hovered else (70, 170, 240), (px, py), pulse, width=3)
            else:
                # Затемняем закрытые планеты и рисуем замок
                dim = pygame.Surface(sprite.get_size(), pygame.SRCALPHA)
                dim.fill((10, 14, 26, 120))
                mask = pygame.Surface(sprite.get_size(), pygame.SRCALPHA)
                pygame.draw.circle(mask, (255, 255, 255, 120), (sprite.get_width() // 2, sprite.get_height() // 2), r)
                dim.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                surface.blit(dim, (px - sprite.get_width() // 2, sprite_y))
                _draw_lock(surface, (px, py))

            if hovered and unlocked:
                tag = "НАЧАТЬ"
            elif unlocked:
                tag = "Доступно"
            else:
                tag = "Закрыто"

            # Стеклянная плашка с названием, чтобы маршрутные пунктиры не задевали текст
            label_w = 176
            pill = pygame.Rect(px - label_w // 2, py + r + 12, label_w, 74)
            plate = pygame.Surface(pill.size, pygame.SRCALPHA)
            pygame.draw.rect(plate, (12, 20, 38, 222), plate.get_rect(), border_radius=12)
            pygame.draw.rect(plate, (65, 130, 210, 160) if unlocked else (60, 70, 95, 150), plate.get_rect(), width=1, border_radius=12)
            surface.blit(plate, pill.topleft)

            num_y = pill.top + 7
            draw_text(surface, f"Уровень {level}", (px, num_y), 21, bold=True,
                      color=(235, 245, 255) if unlocked else (150, 160, 180), anchor="midtop", shadow=True)
            draw_text(surface, _PLANET_NAMES[i], (px, num_y + 25), 16,
                      color=(180, 200, 228) if unlocked else (125, 135, 155), anchor="midtop")
            draw_text(surface, tag, (px, num_y + 46), 15, bold=True,
                      color=(110, 240, 165) if unlocked else (115, 115, 135), anchor="midtop")

        # Кнопка возврата
        self._back_rect = pygame.Rect(w - 200, h - 70, 174, 46)
        draw_button(surface, self._back_rect, "В главное меню", accent=(95, 150, 220),
                    hover=self._back_rect.collidepoint(pygame.mouse.get_pos()), size=19)

        draw_text(
            surface, "Esc — назад в меню  |  Общий банк сохраняется навсегда (позже: корабли и открытие планет)",
            (24, h - 56), 19, (150, 168, 200), anchor="topleft",
        )
        if now < self.notice_until and self.notice:
            draw_text(
                surface, self.notice, (w // 2, h - 78), 22, (255, 195, 105), bold=True, shadow=True, anchor="midtop",
            )
