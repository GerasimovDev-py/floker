"""Пули и ракеты игрока."""

import math

import pygame

from ..constants import BULLET_HEIGHT, BULLET_SPEED, BULLET_WIDTH
from ..sprites import get_bolt_sprite, get_player_rocket_sprite
from ..textures import blit_anim_frame, get_scaled_surface, get_texture


class Bullet:
    def __init__(
        self,
        center_x: int,
        center_y: int,
        direction: tuple[float, float],
        damage: int = 20,
        speed_mult: float = 1.0,
        is_rocket: bool = False,
        splash_radius: int = 0,
    ) -> None:
        self.x = float(center_x)
        self.y = float(center_y)
        speed = BULLET_SPEED * speed_mult * (0.78 if is_rocket else 1.0)
        self.vx = direction[0] * speed
        self.vy = direction[1] * speed
        self.damage = damage
        self.is_rocket = is_rocket
        self.splash_radius = splash_radius
        self.trail: list[tuple[int, int]] = []
        self.rect = pygame.Rect(0, 0, 14 if is_rocket else BULLET_WIDTH, 16 if is_rocket else BULLET_HEIGHT)
        self.rect.center = (center_x, center_y)

    def update(self) -> None:
        self.x += self.vx
        self.y += self.vy
        self.rect.center = (round(self.x), round(self.y))
        if self.is_rocket:
            self.trail.append(self.rect.center)
            if len(self.trail) > 16:
                self.trail.pop(0)

    def is_offscreen(self, width: int, height: int) -> bool:
        return (
            self.rect.right < 0
            or self.rect.left > width
            or self.rect.bottom < 0
            or self.rect.top > height
        )

    def draw(self, surface: pygame.Surface) -> None:
        if not self.is_rocket:
            angle_deg = math.degrees(math.atan2(self.vy, self.vx))
            bolt = get_bolt_sprite(angle_deg)
            surface.blit(bolt, bolt.get_rect(center=self.rect.center), special_flags=pygame.BLEND_RGB_ADD)
            return

        # Фиолетовый трассер ракеты — спрайты шлейфа
        n = len(self.trail)
        puff_src = get_texture("particles/rocket_trail_puff.png")
        for i, pt in enumerate(self.trail):
            ratio = (i + 1) / max(1, n)
            r_outer = max(1, round(9 * ratio))
            if puff_src is not None:
                d = r_outer * 2
                sp = get_scaled_surface(puff_src, "rocket_puff", d, d)
                surface.blit(sp, sp.get_rect(center=pt))
            else:
                pygame.draw.circle(surface, (70, 15, 105), pt, r_outer)
                pygame.draw.circle(surface, (155, 55, 235), pt, max(1, round(r_outer * 0.55)))

        # Корпус ракеты из спрайта и кадровое фиолетовое пламя хвоста
        angle = math.atan2(self.vy, self.vx)
        fwd = (math.cos(angle), math.sin(angle))
        side = (-math.sin(angle), math.cos(angle))
        cx, cy = self.rect.center
        deg = -math.degrees(angle) - 90
        body_img = get_player_rocket_sprite()
        rot = pygame.transform.rotozoom(body_img, deg, 1.0)
        surface.blit(rot, rot.get_rect(center=(cx, cy)))

        ex, ey = cx - fwd[0] * 12, cy - fwd[1] * 12
        if not blit_anim_frame(surface, "rocket_thruster", pygame.time.get_ticks() // 40, (ex, ey),
                               rot_deg=deg, use_pivot=True):
            tail = (cx - fwd[0] * 14, cy - fwd[1] * 14)
            pygame.draw.circle(surface, (235, 170, 255), (round(tail[0]), round(tail[1])), 4)
            pygame.draw.circle(surface, (205, 85, 255), self.rect.center, 11, width=2)
