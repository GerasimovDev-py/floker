"""Единая дизайн-тема UI: стеклянные панели с градиентом, угловыми акцентами и кнопки."""

import pygame

from .fonts import draw_text

# Цветовая кодировка категорий улучшений
CATEGORY_COLORS = {
    "base_hp": (95, 230, 135),
    "move_speed": (95, 205, 255),
    "bullet_speed": (110, 215, 255),
    "fire_rate": (255, 170, 70),
    "damage": (255, 110, 110),
    "spread": (255, 200, 95),
    "turret": (120, 215, 255),
    "squad": (105, 150, 255),
    "repair": (80, 225, 185),
    "minigun": (255, 155, 85),
    "rocket": (205, 115, 255),
    "cannon": (140, 195, 255),
    "reroll": (150, 180, 255),
    "bank": (95, 235, 220),
}

_panel_cache: dict[tuple, pygame.Surface] = {}
_btn_cache: dict[tuple, pygame.Surface] = {}


def _rounded_gradient(w: int, h: int, radius: int, top_rgb: tuple, bot_rgb: tuple) -> pygame.Surface:
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        t = y / max(1, h - 1)
        col = tuple(round(top_rgb[i] + (bot_rgb[i] - top_rgb[i]) * t) for i in range(3)) + (255,)
        pygame.draw.line(surf, col, (0, y), (w, y))
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, w, h), border_radius=radius)
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return surf


def _corner_brackets(surface: pygame.Surface, rect: pygame.Rect, color: tuple, length: int = 10) -> None:
    x1, y1, x2, y2 = rect.left + 3, rect.top + 3, rect.right - 3, rect.bottom - 3
    # Четыре угловых «скобки»
    for pts in (
        [(x1 + length, y1), (x1, y1), (x1, y1 + length)],
        [(x2 - length, y1), (x2, y1), (x2, y1 + length)],
        [(x1, y2 - length), (x1, y2), (x1 + length, y2)],
        [(x2, y2 - length), (x2, y2), (x2 - length, y2)],
    ):
        pygame.draw.lines(surface, color, False, pts, 2)


def draw_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    *,
    accent: tuple = (85, 155, 235),
    alpha: int = 228,
    radius: int = 14,
    brackets: bool = True,
) -> None:
    key = (rect.width, rect.height, accent, alpha, radius)
    bg = _panel_cache.get(key)
    if bg is None:
        if len(_panel_cache) > 160:
            _panel_cache.clear()
        body = _rounded_gradient(rect.width, rect.height, radius, (22, 32, 52), (13, 19, 33))
        bg = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        bg.blit(body, (0, 0))
        bg.set_alpha(alpha)
        pygame.draw.rect(bg, (*accent, min(255, alpha)), (0, 0, rect.width, rect.height), width=2, border_radius=radius)
        # Верхняя тонкая светлая линия для объёма стекла
        pygame.draw.line(bg, (255, 255, 255, 45), (radius, 2), (rect.width - radius, 2), 1)
        _panel_cache[key] = bg

    # Мягкая тень под панелью
    shadow = pygame.Surface((rect.width + 8, rect.height + 8), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, 110), (4, 4, rect.width, rect.height), border_radius=radius)
    surface.blit(shadow, (rect.left - 4, rect.top - 2))
    surface.blit(bg, rect.topleft)
    if brackets:
        _corner_brackets(surface, rect, accent, max(8, min(14, rect.width // 12)))


def draw_button(
    surface: pygame.Surface,
    rect: pygame.Rect,
    label: str,
    *,
    accent: tuple = (95, 175, 255),
    hover: bool = False,
    enabled: bool = True,
    size: int = 21,
    icon_key: str | None = None,
) -> None:
    if not enabled:
        bg_top, bg_bot, bcol, tcol = (34, 40, 54), (24, 29, 40), (75, 85, 105), (135, 145, 165)
    elif hover:
        bg_top = tuple(min(255, round(c * 0.52 + 45)) for c in accent)
        bg_bot = tuple(min(255, round(c * 0.32 + 22)) for c in accent)
        bcol = accent
        tcol = (255, 255, 255)
    else:
        bg_top = tuple(min(255, round(c * 0.28 + 20)) for c in accent)
        bg_bot = tuple(min(255, round(c * 0.18 + 12)) for c in accent)
        bcol = tuple(min(255, round(c * 0.72)) for c in accent)
        tcol = (235, 243, 255)

    key = (rect.width, rect.height, bg_top, bg_bot, bcol)
    bg = _btn_cache.get(key)
    if bg is None:
        if len(_btn_cache) > 180:
            _btn_cache.clear()
        bg = _rounded_gradient(rect.width, rect.height, 11, bg_top, bg_bot)
        pygame.draw.rect(bg, bcol, (0, 0, rect.width, rect.height), width=2, border_radius=11)
        _btn_cache[key] = bg
    surface.blit(bg, rect.topleft)

    if icon_key:
        from .fonts import render_text
        from .icons import draw_item_icon

        icon_size = min(30, rect.height - 14)
        label_img = render_text(label, size, tcol, bold=hover and enabled, shadow=True)
        gap = 9
        group_w = icon_size + gap + label_img.get_width()
        start_x = rect.centerx - group_w // 2
        draw_item_icon(surface, icon_key, (start_x + icon_size // 2, rect.centery), icon_size)
        surface.blit(label_img, (start_x + icon_size + gap, rect.centery - label_img.get_height() // 2))
    else:
        draw_text(surface, label, rect.center, size, tcol, bold=hover and enabled, anchor="center", shadow=True)


def draw_keycap_hint(surface: pygame.Surface, items: list[tuple[str, str]], center_x: int, y: int, size: int = 16) -> None:
    """Рисует красивые «клавиши» [WASD] — текст в ряд по центру."""
    from ..constants import WHITE

    pad_x = 8
    cap_h = size + 12
    cap_widths = []
    for key_text, _ in items:
        from .fonts import render_text

        tw = render_text(key_text, size, WHITE, bold=True, shadow=False).get_width()
        cap_widths.append(tw + pad_x * 2)

    label_font_size = size
    from .fonts import render_text

    lbl_surfs = [render_text(lbl, label_font_size, (175, 192, 220), shadow=False) for _, lbl in items]
    gap_inner = 8
    gap_outer = 22
    total = sum(cap_widths) + sum(s.get_width() for s in lbl_surfs) + gap_inner * len(items) + gap_outer * max(0, len(items) - 1)
    x = round(center_x - total / 2)
    for (key_text, _), cw, lbl_s in zip(items, cap_widths, lbl_surfs):
        cap_rect = pygame.Rect(x, round(y - cap_h / 2), cw, cap_h)
        pygame.draw.rect(surface, (28, 38, 60), cap_rect, border_radius=6)
        pygame.draw.rect(surface, (95, 130, 185), cap_rect, width=1, border_radius=6)
        draw_text(surface, key_text, cap_rect.center, size, (230, 240, 255), bold=True, shadow=False, anchor="center")
        surface.blit(lbl_s, (x + cw + gap_inner, round(y - lbl_s.get_height() / 2)))
        x += cw + gap_inner + lbl_s.get_width() + gap_outer
