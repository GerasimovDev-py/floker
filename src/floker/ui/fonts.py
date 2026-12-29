"""Чёткий и контрастный рендеринг текста с естественным хинтингом и аккуратной обводкой."""

import os

import pygame

# Точные файлы шрифтов с нормальной жирностью и полной поддержкой кириллицы
_WIN_FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")

_FONT_FILES = {
    ("ui", False): ["segoeui.ttf", "tahoma.ttf", "calibri.ttf", "arial.ttf"],
    ("ui", True): ["segoeuib.ttf", "tahomabd.ttf", "calibrib.ttf", "arialbd.ttf"],
    ("title", False): ["segoeuib.ttf", "seguibl.ttf", "bahnschrift.ttf", "segoeui.ttf"],
    ("title", True): ["seguibl.ttf", "segoeuib.ttf", "bahnschrift.ttf", "segoeui.ttf"],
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
    for name in ("dejavusans", "arial", "tahoma"):
        path = pygame.font.match_font(name, bold=bold)
        if path:
            return path
    return None


def get_font(size: int, family: str = "ui", bold: bool = False) -> pygame.font.Font:
    """Шрифт сразу в целевом размере — без двойного сглаживания и размытия контуров."""
    key = (max(6, int(size)), family, bold)
    if key not in _font_cache:
        path = _font_path(family, bold)
        _font_cache[key] = pygame.font.Font(path, key[0]) if path else pygame.font.Font(None, key[0])
    return _font_cache[key]


def _render_mask(text: str, font: pygame.font.Font, spacing: int, rgb: tuple[int, int, int]) -> pygame.Surface:
    """Рендерит маску цвета `rgb`. Каждый символ ставится целочисленно на общую базовую линию."""
    if spacing <= 0:
        return font.render(text, True, rgb)

    glyphs = [font.render(ch, True, rgb) for ch in text]
    advances = [font.size(ch)[0] for ch in text]
    width = sum(advances) + spacing * max(0, len(text) - 1)
    height = font.get_height()
    surf = pygame.Surface((max(1, width), height), pygame.SRCALPHA)
    x = 0
    for glyph, adv in zip(glyphs, advances):
        surf.blit(glyph, (int(round(x)), 0))
        x += adv + spacing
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
    """Возвращает чёткую поверхность ровно по размеру строки (без смещения якоря)."""
    cache_key = (text, size, color, bold, family, gradient, shadow, glow, spacing)
    cached = _text_cache.get(cache_key)
    if cached is not None:
        return cached

    font = get_font(size, family, bold)
    white_mask = _render_mask(text, font, spacing, (255, 255, 255))
    w, h = white_mask.get_size()
    canvas = pygame.Surface((w, h), pygame.SRCALPHA)

    if glow is not None:
        # Мягкое неоновое свечение из чистых цветных копий без размытия альфа-маски ресемплингом
        glow_mask = _render_mask(text, font, spacing, glow)
        offsets = ((0, -3), (0, 3), (-3, 0), (3, 0))
        halo_layer = pygame.Surface((w, h), pygame.SRCALPHA)
        for ox, oy in offsets:
            halo_layer.blit(glow_mask, (ox, oy))
        for ox, oy in ((-2, -2), (2, -2), (-2, 2), (2, 2), (-2, 0), (2, 0), (0, -2), (0, 2)):
            glow_copy = glow_mask.copy()
            glow_copy.set_alpha(34)
            canvas.blit(glow_copy, (ox, oy))
        halo_layer.set_alpha(22)
        canvas.blit(halo_layer, (0, 0))

    if shadow:
        # Тонкая тёмная окантовка + короткая тень на 1px: текст читается на ярком фоне без «двоения» букв
        stroke = _render_mask(text, font, spacing, (4, 9, 20))
        stroke.set_alpha(95)
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            canvas.blit(stroke, (ox, oy))
        drop = _render_mask(text, font, spacing, (0, 3, 10))
        drop.set_alpha(175)
        canvas.blit(drop, (0, 2))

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
        canvas.blit(_render_mask(text, font, spacing, color), (0, 0))

    if len(_text_cache) > 1200:
        _text_cache.clear()
    _text_cache[cache_key] = canvas
    return canvas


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
    """Рисует текст с привязкой по реальному прямоугольнику строки (без сдвигов от тени/свечения)."""
    img = render_text(text, size, color, **style)
    rect = img.get_rect()
    setattr(rect, anchor, pos)
    surface.blit(img, rect)
    return rect
