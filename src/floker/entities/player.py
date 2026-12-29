"""Корабль игрока."""

import math
import random

import pygame

from ..constants import (
    HEIGHT,
    PLAYER_HEIGHT,
    PLAYER_SPEED,
    PLAYER_WIDTH,
    WIDTH,
)

from ..sprites import get_engine_glow, get_ship_sprite


class Player:
    def __init__(self) -> None:
        disp = pygame.display.get_surface()
        w, h = disp.get_size() if disp else (WIDTH, HEIGHT)
        self.rect = pygame.Rect(
            w // 2 - PLAYER_WIDTH // 2,
            h - 90,
            PLAYER_WIDTH,
            PLAYER_HEIGHT,
        )
        self.speed = PLAYER_SPEED
        self.angle = -math.pi / 2  # направление носа (по умолчанию вверх)
        self._cached_deg: float | None = None
        self._rotated_sprite: pygame.Surface | None = None

    def move(self, keys: pygame.key.ScancodeWrapper) -> None:
        dx = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(
            keys[pygame.K_a] or keys[pygame.K_LEFT]
        )
        dy = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(
            keys[pygame.K_w] or keys[pygame.K_UP]
        )
        if dx or dy:
            length = math.hypot(dx, dy)
            self.rect.x += round(dx / length * self.speed)
            self.rect.y += round(dy / length * self.speed)
            disp = pygame.display.get_surface()
            w, h = disp.get_size() if disp else (WIDTH, HEIGHT)
            self.rect.clamp_ip(pygame.Rect(0, 0, w, h))

    def aim_at(self, target: tuple[int, int]) -> None:
        self.angle = math.atan2(
            target[1] - self.rect.centery, target[0] - self.rect.centerx
        )

    def shoot_direction(self, target: tuple[int, int]) -> tuple[float, float]:
        dx = target[0] - self.rect.centerx
        dy = target[1] - self.rect.centery
        length = math.hypot(dx, dy)
        if length == 0:
            return (0.0, -1.0)
        return (dx / length, dy / length)

    def draw(self, surface: pygame.Surface) -> None:
        cx, cy = self.rect.center
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))

        # Сдвоенные реактивные сопла с пламенем и свечением (рисуются позади корпуса)
        glow = get_engine_glow()
        for offset in (-6.5, 6.5):
            ex = cx - fwd[0] * 20 + side[0] * offset
            ey = cy - fwd[1] * 20 + side[1] * offset
            flame_len = random.randint(14, 24)
            tip = (ex - fwd[0] * flame_len, ey - fwd[1] * flame_len)
            plume = [
                (ex + side[0] * 3.2, ey + side[1] * 3.2),
                tip,
                (ex - side[0] * 3.2, ey - side[1] * 3.2),
            ]
            pygame.draw.polygon(surface, (255, 115, 30), plume)
            inner_tip = (ex - fwd[0] * flame_len * 0.55, ey - fwd[1] * flame_len * 0.55)
            pygame.draw.polygon(
                surface,
                (255, 225, 150),
                [(ex + side[0] * 1.5, ey + side[1] * 1.5), inner_tip, (ex - side[0] * 1.5, ey - side[1] * 1.5)],
            )
            surface.blit(glow, glow.get_rect(center=(round(ex), round(ey))), special_flags=pygame.BLEND_RGB_ADD)

        deg = -math.degrees(self.angle) - 90
        if self._rotated_sprite is None or self._cached_deg is None or abs(deg - self._cached_deg) > 0.8:
            self._rotated_sprite = pygame.transform.rotozoom(get_ship_sprite(), deg, 1.0)
            self._cached_deg = deg
        surface.blit(self._rotated_sprite, self._rotated_sprite.get_rect(center=(cx, cy)))
