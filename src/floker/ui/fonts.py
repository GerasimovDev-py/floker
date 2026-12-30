"""Гладкий и чёткий рендеринг текста: 2× суперсемплинг FreeType с площадным сглаживанием и лёгкой тенью."""

import os

import pygame

_WIN_FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")

# Чистые экранные шрифты с полной кириллицей. Для заголовков используем Bold (не сверхтяжёлый Black,
# который с контуром давал «размазанные» буквы).
_FONT_FILES = {
    ("ui", False): ["segoeui.ttf", "tahoma.ttf", "calibri.ttf", "arial.ttf"],
    ("ui", True): ["segoeuib.ttf", "calibrib.ttf", "tahomabd.ttf", "arialbd.ttf"],
    ("title", False): ["segoeui.ttf", "calibri.ttf", "tahoma.ttf"],
    ("title", True): ["segoeuib.ttf", "calibrib.ttf", "tahomabd.ttf", "arialbd.ttf"],
    ("tech", False): ["bahnschrift.ttf", "segoeui.ttf", "tahoma.ttf"],
    ("tech", True): ["bahnschrift.ttf", "segoeuib.ttf", "tahomabd.ttf"],
}

_font_cache: dict[tuple[int, str, bool], pygame.font.Font] = {}
_text_cache: dict[tuple, pygame.Surface] = {}


def _font_path(family: str, bold: bool) -> str | None:
    for name in _FONT_FILES.get((family, bold), _FONT_FILES[("ui", False)]):
        candidate = os.path.join(_WIN_FONTS, name)
        if os.path.exists(candidate):
            return candidate
    for name in ("segoeui", "calibri", "dejavusans", "arial", "tahoma"):
        path = pygame.font.match_font(name, bold=bold)
        if path:
            return path
    return None


def get_font(size: int, family: str = "ui", bold: bool = False) -> pygame.font.Font:
    key = (max(6, int(size)), family, bold)
    if key not in _font_cache:
        path = _font_path(family, bold)
        _font_cache[key] = pygame.font.Font(path, key[0]) if path else pygame.font.Font(None, key[0])
    return _font_cache[key]


def _render_hi_mask(text: str, font_hi: pygame.font.Font, spacing_hi: int, rgb) -> pygame.Surface:
    """Рисует маску в удвоенном разрешении (spacing_hi — трекинг в координатах удвоенного размера)."""
    if spacing_hi <= 0:
        return font_hi.render(text, True, rgb)
    glyphs = [font_hi.render(ch, True, rgb) for ch in text]
    advances = [font_hi.size(ch)[0] for ch in text]
    width = sum(advances) + spacing_hi * max(0, len(text) - 1)
    height = font_hi.get_height()
    surf = pygame.Surface((max(1, width), height), pygame.SRCALPHA)
    x = 0.0
    for glyph, adv in zip(glyphs, advances):
        surf.blit(glyph, (int(round(x)), 0))
        x += adv + spacing_hi
    return surf


def render_text(
    text: str,
    size: int,
    color: tuple[int, int, int] = (255, 255, 255),
    *,
    bold: bool = False,
    family: str = "ui",
    gradient: tuple[tuple[int, int, int], tuple[int, int, int]] | None = None,
    shadow: bool = True,
    glow: tuple[int, int, int] | None = None,
    spacing: int = 0,
) -> pygame.Surface:
    """Рисует строку через 2× суперсемплинг и площадной smoothscale.

    Pygame поддерживает сглаживание глифов (antialias=True), но базовый FreeType-хинтинг на мелких
    кеглях даёт ступенчатые кончики букв. Рендер в 2 раза больше и уменьшение площадным фильтром
    (`smoothscale`) сглаживает контуры без размытия, а лёгкая одинарная тень вместо 4-направленной
    чёрной обводки не съедает тонкие штрихи букв.
    """
    size = max(6, int(size))
    cache_key = ("ss2", text, size, color, bold, family, gradient, shadow, glow, spacing)
    cached = _text_cache.get(cache_key)
    if cached is not None:
        return cached

    font_hi = get_font(size * 2, family, bold)
    spacing_hi = int(spacing) * 2
    raw_hi = _render_hi_mask(text, font_hi, spacing_hi, (255, 255, 255))
    w = max(1, round(raw_hi.get_width() / 2))
    h = max(1, round(raw_hi.get_height() / 2))
    white_mask = pygame.transform.smoothscale(raw_hi, (w, h))
    canvas = pygame.Surface((w, h), pygame.SRCALPHA)

    if glow is not None:
        # Мягкая рассеянная дымка свечения (малые альфы, без блочного двоения символов)
        glow_mask = pygame.transform.smoothscale(
            _render_hi_mask(text, font_hi, spacing_hi, glow), (w, h)
        )
        for ox, oy, a in ((0, -2, 24), (0, 2, 24), (-2, 0, 24), (2, 0, 24), (-1, -1, 34), (1, -1, 34), (-1, 1, 34), (1, 1, 34), (0, 0, 40)):
            g = glow_mask.copy()
            g.set_alpha(a)
            canvas.blit(g, (ox, oy))

    if shadow:
        # Тонкая мягкая тень: на мелком тексте только смещение в 1 px с умеренной альфой, без тёмного ободка
        if size >= 20:
            outline = pygame.transform.smoothscale(
                _render_hi_mask(text, font_hi, spacing_hi, (5, 10, 22)), (w, h)
            )
            outline.set_alpha(52)
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                canvas.blit(outline, (ox, oy))
        drop = pygame.transform.smoothscale(
            _render_hi_mask(text, font_hi, spacing_hi, (3, 6, 16)), (w, h)
        )
        drop.set_alpha(105)
        canvas.blit(drop, (0, 1))

    if gradient is not None:
        top_c, bot_c = gradient
        main = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            t = y / max(1, h - 1)
            row_color = tuple(round(top_c[i] + (bot_c[i] - top_c[i]) * t) for i in range(3)) + (255,)
            pygame.draw.line(main, row_color, (0, y), (w, y), 1)
        main.blit(white_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        canvas.blit(main, (0, 0))
    else:
        canvas.blit(_render_hi_mask_colored(font_hi, text, spacing_hi, (w, h), color), (0, 0))

    if len(_text_cache) > 1200:
        _text_cache.clear()
    _text_cache[cache_key] = canvas
    return canvas


def _render_hi_mask_colored(font_hi, text: str, spacing_hi: int, out_size: tuple[int, int], color) -> pygame.Surface:
    return pygame.transform.smoothscale(_render_hi_mask(text, font_hi, spacing_hi, color), out_size)


def text_width(
    text: str,
    size: int,
    *,
    bold: bool = False,
    family: str = "ui",
    spacing: int = 0,
) -> int:
    """Точная ширина строки для выравнивания элементов интерфейса."""
    return render_text(text, size, (255, 255, 255), bold=bold, family=family, shadow=False, spacing=spacing).get_width()


def draw_text(
    surface: pygame.Surface,
    text: str,
    pos: tuple[int, int],
    size: int,
    color: tuple[int, int, int] = (255, 255, 255),
    anchor: str = "topleft",
    **style,
) -> pygame.Rect:
    """Рисует текст с привязкой по реальному прямоугольнику строки."""
    img = render_text(text, size, color, **style)
    rect = img.get_rect()
    setattr(rect, anchor, pos)
    surface.blit(img, rect)
    return rect
