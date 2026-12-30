"""Единая аккуратная панель «Ур. игрока + полоска опыта + числа» в одну строку на одной линии."""

import pygame

from .fonts import draw_text, text_width
from .theme import draw_panel


def draw_player_xp_panel(surface: pygame.Surface, level: int, xp: int, need: int, rect: pygame.Rect) -> None:
    """Рисует уровень, прогресс-бар и значение XP строго в одну горизонтальную линию внутри рамки."""
    draw_panel(surface, rect, accent=(150, 112, 240), alpha=234, radius=10, brackets=False)

    cy = rect.centery  # единая вертикальная ось для текста, полоски и чисел
    need = max(1, int(need))
    xp = max(0, int(xp))
    ratio = max(0.0, min(1.0, xp / need))

    label = f"Ур. игрока {int(level)}"
    lbl_size = 12 if rect.width < 250 else 13
    num_txt = f"{xp}/{need}"
    num_size = 11 if rect.width < 250 else 12
    lbl_w = text_width(label, lbl_size, bold=True)
    num_w = text_width(num_txt, num_size, bold=True)

    x_label = rect.left + 12
    x_bar_left = x_label + lbl_w + 10
    x_num_right = rect.right - 12
    x_bar_right = x_num_right - num_w - 10
    bar_w = max(24, x_bar_right - x_bar_left)

    # Подпись — ровно по центральной линии бара
    draw_text(surface, label, (x_label, cy), lbl_size, (232, 224, 255), bold=True, anchor="midleft")

    # Полоска на той же оси cy
    bar = pygame.Rect(x_bar_left, round(cy - 7), bar_w, 14)
    pygame.draw.rect(surface, (14, 18, 32), bar, border_radius=7)
    if ratio > 0:
        fw = max(6, min(bar_w, round(bar.width * ratio)))
        fill = pygame.Rect(bar.x, bar.y, fw, bar.height)
        pygame.draw.rect(surface, (140, 92, 240), fill, border_radius=7)
        pygame.draw.rect(surface, (182, 142, 255), pygame.Rect(fill.x, fill.y, fill.w, max(3, fill.height // 2)), border_radius=5)
    pygame.draw.rect(surface, (110, 85, 175), bar, width=1, border_radius=7)

    # Числа опыта — тоже на той же оси справа от полоски, строго внутри панели
    draw_text(surface, num_txt, (x_num_right, cy), num_size, (226, 216, 255), bold=True, anchor="midright")
