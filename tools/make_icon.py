"""Генерирует фирменную иконку игры: assets/icon.ico (мультиразмер) и assets/icon_256.png для окна Pygame.

Запуск: .venv/Scripts/python.exe tools/make_icon.py
"""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def draw_icon_base(size: int = 1024) -> pygame.Surface:
    """Тёмный космический бейдж с планетой, орбитальным кольцом и кораблём «Страж» по центру."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    pad = round(size * 0.045)
    radius = round(size * 0.22)

    # Фоновый вертикальный градиент глубокого космоса
    bg = pygame.Surface((size, size), pygame.SRCALPHA)
    for y in range(size):
        t = y / max(1, size - 1)
        col = (
            round(14 + (36 - 14) * t),
            round(24 + (52 - 24) * t),
            round(56 + (96 - 56) * t),
            255,
        )
        pygame.draw.line(bg, col, (0, y), (size, y))
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), pygame.Rect(pad, pad, size - 2 * pad, size - 2 * pad), border_radius=radius)
    bg.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    s.blit(bg, (0, 0))

    # Мягкое голубое свечение за кораблём
    glow = pygame.Surface((size, size), pygame.SRCALPHA)
    for r in range(round(size * 0.42), 0, -6):
        alpha = round(3.2 * (1.0 - r / (size * 0.42)) ** 1.4)
        pygame.draw.circle(glow, (70, 170, 255, alpha), (c, c), r)
    s.blit(glow, (0, 0))

    # Планета снизу с орбитальным кольцом (отсылки к кампании планет)
    planet_r = round(size * 0.23)
    pcx, pcy = round(size * 0.30), round(size * 0.86)
    pygame.draw.circle(s, (28, 76, 130), (pcx, pcy), planet_r)
    pygame.draw.circle(s, (48, 126, 195), (pcx, pcy - planet_r // 5), int(planet_r * 0.92))
    ring = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(ring, (120, 210, 255, 200), (pcx - int(planet_r * 1.65), pcy - planet_r // 3,
                                                     int(planet_r * 3.3), int(planet_r * 0.72)), width=max(4, size // 90))
    ring_surf = ring.copy()
    # Обрежем кольцо планеты по скруглённому силуэту бейджа, чтобы линии не выступали за углы
    ring_surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    s.blit(ring_surf, (0, 0))

    # Звёзды на фоне
    for sx, sy, sr in ((0.24, 0.24, 0.008), (0.76, 0.20, 0.010), (0.82, 0.36, 0.007), (0.20, 0.48, 0.007)):
        pygame.draw.circle(s, (220, 238, 255, 220), (round(size * sx), round(size * sy)), max(2, round(size * sr)))

    # Пламя двигателя корабля
    flame_cx = c
    for width, h_factor, col in (
        (0.20, 0.33, (255, 95, 30, 220)),
        (0.12, 0.26, (255, 190, 60, 240)),
        (0.06, 0.18, (255, 245, 200, 250)),
    ):
        fw, fh = round(size * width), round(size * h_factor)
        top = round(size * 0.60)
        pygame.draw.polygon(s, col, [(flame_cx - fw // 2, top), (flame_cx + fw // 2, top), (flame_cx, top + fh)])

    # Игровой HD-спрайт корабля игрока по центру (нос вверх)
    ship_path = ROOT / "textures" / "ships" / "player_hd.png"
    if ship_path.exists():
        ship = pygame.image.load(str(ship_path)).convert_alpha()
        target_w = round(size * 0.66)
        scale = target_w / ship.get_width()
        ship = pygame.transform.smoothscale(ship, (target_w, round(ship.get_height() * scale)))
        s.blit(ship, ship.get_rect(center=(c, round(size * 0.43))))

    # Тонкая светящаяся рамка бейджа
    frame = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.rect(frame, (120, 205, 255, 220), pygame.Rect(pad, pad, size - 2 * pad, size - 2 * pad),
                     width=max(4, round(size * 0.016)), border_radius=radius)
    s.blit(frame, (0, 0))
    return s


def main() -> None:
    pygame.init()
    pygame.display.set_mode((32, 32))
    surf = draw_icon_base(1024)
    assets_dir = ROOT / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    png_path = assets_dir / "icon_256.png"
    ico_path = assets_dir / "icon.ico"

    import io
    buf = io.BytesIO()
    pygame.image.save(surf, str(png_path))

    # Конвертируем в Pillow через PNG-байты и сохраняем мультиразмерный ICO
    raw = pygame.image.tostring(surf, "RGBA")
    img = Image.frombytes("RGBA", surf.get_size(), raw)
    img.save(png_path, format="PNG")
    img.save(ico_path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    pygame.quit()
    print(f"Готово: {png_path} и {ico_path}")


if __name__ == "__main__":
    main()
