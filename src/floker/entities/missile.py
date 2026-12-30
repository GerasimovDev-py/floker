"""Ракета фрегата, летящая в базу: её нужно успеть перехватить до удара."""

import math

import pygame

from ..constants import (
    FRIGATE_MISSILE_DAMAGE,
    FRIGATE_MISSILE_HP,
    FRIGATE_MISSILE_SPEED_PX_S,
)
from ..textures import blit_anim_frame, get_scaled_surface, get_texture

_MISSILE_SPRITE: pygame.Surface | None = None


def _get_missile_sprite() -> pygame.Surface:
    """Корпус ракеты носом вверх (поворачивается вдоль вектора движения к базе)."""
    global _MISSILE_SPRITE
    if _MISSILE_SPRITE is not None:
        return _MISSILE_SPRITE
    tex = get_texture("projectiles/missile_frigate.png")
    if tex is not None:
        _MISSILE_SPRITE = tex
        return tex
    ss = 3
    w, h = 22, 38
    surf = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)

    def pts(seq):
        return [(round(x * ss), round(y * ss)) for x, y in seq]

    # Крылья и стабилизаторы
    pygame.draw.polygon(surf, (90, 30, 36), pts([(6, 23), (1, 32), (7, 30)]))
    pygame.draw.polygon(surf, (90, 30, 36), pts([(16, 23), (21, 32), (15, 30)]))
    # Корпус с градиентом стали
    pygame.draw.rect(surf, (168, 176, 188), (6 * ss, 9 * ss, 10 * ss, 23 * ss), border_radius=2 * ss)
    pygame.draw.rect(surf, (228, 234, 242), (8 * ss, 10 * ss, 3 * ss, 20 * ss))
    pygame.draw.rect(surf, (110, 118, 132), (6 * ss, 9 * ss, 10 * ss, 23 * ss), width=ss, border_radius=2 * ss)
    # Красная боевая часть (БЧ) — сигнальный маркер опасности
    pygame.draw.polygon(surf, (220, 36, 44), pts([(11, 1), (16.5, 10), (5.5, 10)]))
    pygame.draw.polygon(surf, (255, 120, 110), pts([(11, 2), (13.5, 8), (9, 8)]))
    pygame.draw.rect(surf, (215, 38, 44), (6 * ss, 18 * ss, 10 * ss, 3 * ss))

    _MISSILE_SPRITE = pygame.transform.smoothscale(surf, (w, h))
    return _MISSILE_SPRITE


class BaseMissile:
    """Ракета по базе: летит по плавной дуге фиксированное время и наносит 50 HP при ударе."""

    damage_to_base = FRIGATE_MISSILE_DAMAGE

    def __init__(
        self,
        x: float,
        y: float,
        target_x: float,
        target_y: float,
        now: int,
        flight_ms: int | None = None,
    ) -> None:
        dist = math.hypot(target_x - x, target_y - y)
        if flight_ms is None:
            flight_ms = round(dist / FRIGATE_MISSILE_SPEED_PX_S * 1000)
            flight_ms = max(3800, min(6000, flight_ms))
        self.born_at = now
        self.flight_ms = max(500, flight_ms)
        self.sx, self.sy = float(x), float(y)
        self.tx, self.ty = float(target_x), float(target_y)
        self.x, self.y = float(x), float(y)
        self.angle = math.pi / 2
        self.curve = ((self.tx - self.sx) * -0.22) + (40 if (int(abs(x)) % 2 == 0) else -40)
        self.progress = 0.0
        self.max_hp = FRIGATE_MISSILE_HP
        self.hp = FRIGATE_MISSILE_HP
        self.rect = pygame.Rect(0, 0, 22, 32)  # чуть шире корпуса — игроку легче перехватить
        self.rect.center = (round(self.x), round(self.y))
        self.smoke: list[tuple[int, int]] = []

    def shift_time(self, delta_ms: int) -> None:
        self.born_at += delta_ms

    def take_damage(self, amount: int) -> bool:
        self.hp = max(0, self.hp - amount)
        return self.hp <= 0

    def _point_at(self, p: float) -> tuple[float, float]:
        dx, dy = self.tx - self.sx, self.ty - self.sy
        length = max(1.0, math.hypot(dx, dy))
        px, py = -dy / length, dx / length
        off = math.sin(math.pi * p) * self.curve
        return (self.sx + dx * p + px * off, self.sy + dy * p + py * off)

    def update(self, now: int) -> bool:
        """Возвращает True, если ракета долетела до базы в этом кадре."""
        p = max(0.0, min(1.0, (now - self.born_at) / self.flight_ms))
        nx, ny = self._point_at(p)
        if math.hypot(nx - self.x, ny - self.y) > 0.05:
            self.angle = math.atan2(ny - self.y, nx - self.x)
        self.x, self.y = nx, ny
        self.progress = p
        self.rect.center = (round(self.x), round(self.y))
        self.smoke.append((round(self.x), round(self.y)))
        if len(self.smoke) > 22:
            self.smoke.pop(0)
        return p >= 1.0

    def draw(self, surface: pygame.Surface, now: int) -> None:
        # Призрачная траектория и мигающий маркер точки удара на базе (прямая отрисовка без полноэкранных слоёв)
        for k in range(1, 12):
            pa = self.progress + (1.0 - self.progress) * (k / 12.0)
            pb = self.progress + (1.0 - self.progress) * ((k + 0.5) / 12.0)
            if pa >= 1.0:
                break
            pygame.draw.line(surface, (112, 24, 34), self._point_at(pa), self._point_at(min(1.0, pb)), 1)
        tx, ty = round(self.tx), round(self.ty)
        if not blit_anim_frame(surface, "missile_marker", now // 85, (tx, ty)):
            blink = 0.55 + 0.45 * math.sin(now * 0.016)
            pygame.draw.circle(surface, (round(120 + 95 * blink), 35, 48), (tx, ty), 15, width=2)
            pygame.draw.circle(surface, (round(90 + 80 * blink), 28, 40), (tx, ty), 5)

        # Дымный шлейф — мягкие спрайты дыма вместо рисования кругов
        n = len(self.smoke)
        smoke_src = get_texture("particles/particle_smoke.png")
        for i, pt in enumerate(self.smoke):
            frac = (i + 1) / max(1, n)
            r = 2 + round(6 * frac)
            if smoke_src is not None:
                d = r * 2
                sp = get_scaled_surface(smoke_src, "missile_smoke", d, d, round(70 + 130 * frac))
                surface.blit(sp, sp.get_rect(center=pt))
            else:
                shade = 45 + round(50 * frac)
                pygame.draw.circle(surface, (shade, shade - 4, shade), pt, r)

        deg = -math.degrees(self.angle) - 90
        rot = pygame.transform.rotozoom(_get_missile_sprite(), deg, 1.0)
        surface.blit(rot, rot.get_rect(center=self.rect.center))

        # Оранжевое пламя из хвоста (спрайтовая анимация)
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))
        ex, ey = self.x - fwd[0] * 16, self.y - fwd[1] * 16
        if not blit_anim_frame(surface, "missile_thruster", now // 42, (ex, ey), rot_deg=deg, use_pivot=True):
            flick = 11.0 + 4.0 * math.sin(now * 0.06)
            tip = (ex - fwd[0] * flick, ey - fwd[1] * flick)
            pygame.draw.polygon(surface, (255, 140, 30), [
                tip, (ex + side[0] * 4, ey + side[1] * 4), (ex - side[0] * 4, ey - side[1] * 4)
            ])
            pygame.draw.circle(surface, (255, 235, 170), (round(ex), round(ey)), 3)

        # Яркие красные угловые скобы оповещения — игрок сразу замечает цель-ракету
        pulse = 19 + round(2 * math.sin(now * 0.015))
        cx, cy = self.rect.center
        if not blit_anim_frame(surface, "missile_brackets", now // 85, (cx, cy)):
            for sx in (-1, 1):
                for sy in (-1, 1):
                    px, py = cx + sx * pulse, cy + sy * pulse
                    pygame.draw.line(surface, (255, 70, 80), (px - sx * 6, py), (px, py), 2)
                    pygame.draw.line(surface, (255, 70, 80), (px, py - sy * 6), (px, py), 2)

        # Маленькая шкала прочности ракеты
        bar = pygame.Rect(cx - 16, cy - pulse - 10, 32, 4)
        pygame.draw.rect(surface, (24, 10, 14), bar, border_radius=2)
        fw = round(bar.width * max(0.0, self.hp / self.max_hp))
        if fw > 0:
            pygame.draw.rect(surface, (255, 85, 75), pygame.Rect(bar.x, bar.y, fw, 4), border_radius=2)
