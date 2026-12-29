"""Красивый и мягкий рендеринг текста: суперсемплинг, тени, свечение и градиенты."""

import os

import pygame

# Точные файлы шрифтов с нормальной (не Light/Condensed) жирностью и кириллицей
_WIN_FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")

_FONT_FILES = {
    ("ui", False): ["segoeui.ttf", "tahoma.ttf", "calibri.ttf", "trebuc.ttf", "arial.ttf"],
    ("ui", True): ["segoeuib.ttf", "tahomabd.ttf", "calibrib.ttf", "trebucbd.ttf", "arialbd.ttf"],
    ("title", False): ["seguibl.ttf", "segoeuib.ttf", "bahnschrift.ttf", "segoeui.ttf"],
    ("title", True): ["seguibl.ttf", "segoeuib.ttf", "bahnschrift.ttf", "segoeui.ttf"],
    ("tech", False): ["bahnschrift.ttf", "segoeui.ttf", "tahoma.ttf"],
    ("tech", True): ["bahnschrift.ttf", "segoeuib.ttf", "tahomabd.ttf"],
}

_LINUX_FONTS = ["dejavusans.ttf", "DejaVuSans.ttf", "liberationsans.ttf"]

_font_cache: dict[tuple[int, str, bool], pygame.font.Font] = {}
_text_cache: dict[tuple, pygame.Surface] = {}

SS = 2  # множитель суперсемплинга для мягкого сглаживания


def _font_path(family: str, bold: bool) -> str | None:
    for name in _FONT_FILES.get((family, bold), _FONT_FILES[("ui", False)]):
        candidate = os.path.join(_WIN_FONTS, name)
        if os.path.exists(candidate):
            return candidate
    for name in _LINUX_FONTS:
        path = pygame.font.match_font(name, bold=bold)
        if path:
            return path
    for name in ("dejavusans", "arial", "tahoma"):
        path = pygame.font.match_font(name, bold=bold)
        if path:
            return path
    return None


def _hi_font(size: int, family: str, bold: bool) -> pygame.font.Font:
    key = (size, family, bold)
    if key not in _font_cache:
        path = _font_path(family, bold)
        _font_cache[key] = pygame.font.Font(path, size * SS) if path else pygame.font.Font(None, size * SS)
    return _font_cache[key]


def _render_white_hi(text: str, font: pygame.font.Font, spacing: int) -> pygame.Surface:
    """Рендерит текст в чистый белый цвет (маска с альфой) в удвоенном размере."""
    if spacing <= 0:
        return font.render(text, True, (255, 255, 255))

    glyphs = [font.render(ch, True, (255, 255, 255)) for ch in text]
    gap = spacing * SS
    width = sum(g.get_width() for g in glyphs) + gap * max(0, len(glyphs) - 1)
    height = max(g.get_height() for g in glyphs)
    surf = pygame.Surface((max(1, width), height), pygame.SRCALPHA)
    x = 0
    for g in glyphs:
        surf.blit(g, (x, 0))
        x += g.get_width() + gap
    return surf


def _soft_blur_mask(mask: pygame.Surface, factor: int = 4) -> pygame.Surface:
    """Мягко размывает альфа-маску через уменьшение и сглаженное увеличение."""
    w, h = mask.get_size()
    tiny = pygame.transform.smoothscale(mask, (max(1, w // factor), max(1, h // factor)))
    return pygame.transform.smoothscale(tiny, (w, h))


def _tint(alpha_mask: pygame.Surface, rgba: tuple[int, int, int, int]) -> pygame.Surface:
    """Окрашивает белую альфа-маску в нужный цвет с сохранением плавной альфы."""
    out = alpha_mask.copy()
    out.fill(rgba, special_flags=pygame.BLEND_RGBA_MULT)
    return out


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
    """Возвращает мягкую сглаженную поверхность с текстом (с кэшированием)."""
    cache_key = (text, size, color, bold, family, gradient, shadow, glow, spacing)
    cached = _text_cache.get(cache_key)
    if cached is not None:
        return cached

    font = _hi_font(size, family, bold)
    white_hi = _render_white_hi(text, font, spacing)
    w = max(1, round(white_hi.get_width() / SS))
    h = max(1, round(white_hi.get_height() / SS))
    white_mask = pygame.transform.smoothscale(white_hi, (w, h))

    if gradient is not None:
        top_c, bot_c = gradient
        main = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            t = y / max(1, h - 1)
            row_color = tuple(round(top_c[i] + (bot_c[i] - top_c[i]) * t) for i in range(3)) + (255,)
            pygame.draw.line(main, row_color, (0, y), (w, y), 1)
        main.blit(white_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    else:
        main = _tint(white_mask, (*color, 255))

    pad = 10
    canvas = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)

    if glow is not None:
        glow_mask = _soft_blur_mask(white_mask, factor=3)
        glow_surf = _tint(glow_mask, (*glow, 170))
        canvas.blit(glow_surf, (pad - 1, pad))
        canvas.blit(glow_surf, (pad + 1, pad))

    if shadow:
        sh_mask = _soft_blur_mask(white_mask, factor=4)
        sh_surf = _tint(sh_mask, (0, 0, 0, 170))
        canvas.blit(sh_surf, (pad, pad + 2))

    canvas.blit(main, (pad, pad))
    result = canvas.subsurface(canvas.get_bounding_rect(min_alpha=1)).copy()

    if len(_text_cache) > 600:
        _text_cache.clear()
    _text_cache[cache_key] = result
    return result


def draw_text(
    surface: pygame.Surface,
    text: str,
    pos: tuple[int, int],
    size: int,
    color: tuple[int, int, int] = (255, 255, 255),
    anchor: str = "topleft",
    **style,
) -> pygame.Rect:
    """Рисует текст с привязкой к точке ('topleft', 'center', 'midtop', 'topright'...)."""
    img = render_text(text, size, color, **style)
    rect = img.get_rect()
    setattr(rect, anchor, pos)
    surface.blit(img, rect)
    return rect
