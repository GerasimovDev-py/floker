"""Ракета фрегата, летящая в базу: её нужно успеть перехватить до удара."""

import math

import pygame

from ..constants import (
    BOSS_HOMING_MISSILE_DAMAGE,
    BOSS_HOMING_MISSILE_HP,
    BOSS_HOMING_MISSILE_LIFE_FRAMES,
    BOSS_HOMING_MISSILE_SPEED,
    BOSS_HOMING_MISSILE_TURN_SPEED,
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


def _wrap_angle(a: float) -> float:
    return (a + math.pi) % math.tau - math.pi


class HomingMissile:
    """Ракета самонаведения линкора: летит ТОЛЬКО за игроком и может быть сбита выстрелами."""

    is_homing = True

    def __init__(
        self,
        x: float,
        y: float,
        initial_angle: float,
        speed: float = BOSS_HOMING_MISSILE_SPEED,
        turn_speed: float = BOSS_HOMING_MISSILE_TURN_SPEED,
        hp: int = BOSS_HOMING_MISSILE_HP,
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.angle = float(initial_angle)
        self.speed = float(speed)
        self.turn_speed = float(turn_speed)
        self.max_hp = int(hp)
        self.hp = int(hp)
        self.damage_to_player = BOSS_HOMING_MISSILE_DAMAGE
        self.life_frames = BOSS_HOMING_MISSILE_LIFE_FRAMES
        self.age_s = 0.0
        self.rect = pygame.Rect(0, 0, 20, 28)  # удобно сбивать выстрелами
        self.rect.center = (round(self.x), round(self.y))
        self.smoke: list[tuple[int, int]] = []

    def take_damage(self, amount: int, *args, **kwargs) -> bool:
        self.hp = max(0, self.hp - amount)
        return self.hp <= 0

    def update(self, target_pos: tuple[float, float] | None, dt_s: float = 1.0 / 75.0) -> bool:
        """Доворачивает ракету на игрока и двигает её. Возвращает True, если ракета самоликвидировалась."""
        dt_s = max(0.0, min(0.1, dt_s))
        self.life_frames -= max(1, round(dt_s * 75.0))
        self.age_s += dt_s
        if self.life_frames <= 0:
            return True

        if target_pos is not None:
            desired = math.atan2(target_pos[1] - self.y, target_pos[0] - self.x)
            diff = _wrap_angle(desired - self.angle)
            max_step = self.turn_speed * dt_s
            self.angle += max(-max_step, min(max_step, diff))

        step = self.speed * (dt_s * 75.0)
        self.x += math.cos(self.angle) * step
        self.y += math.sin(self.angle) * step
        self.rect.center = (round(self.x), round(self.y))

        self.smoke.append((round(self.x), round(self.y)))
        if len(self.smoke) > 16:
            self.smoke.pop(0)
        return False

    def draw(self, surface: pygame.Surface, now: int) -> None:
        # Тёплый оранжево-красный дымный след — отличается от ракет по базе и сразу читается в бою
        n = len(self.smoke)
        smoke_src = get_texture("particles/particle_fire.png")
        for i, pt in enumerate(self.smoke):
            frac = (i + 1) / max(1, n)
            r = max(2, round(6 * frac))
            if smoke_src is not None:
                d = r * 2
                sp = get_scaled_surface(smoke_src, "part_fire", d, d, round(60 + 130 * frac))
                surface.blit(sp, sp.get_rect(center=pt))
            else:
                pygame.draw.circle(surface, (255, round(80 + 100 * frac), 30), pt, r)

        deg = -math.degrees(self.angle) - 90
        rot = pygame.transform.rotozoom(_get_missile_sprite(), deg, 0.82)
        surface.blit(rot, rot.get_rect(center=self.rect.center))

        # Пламя двигателя
        fwd = (math.cos(self.angle), math.sin(self.angle))
        ex, ey = self.x - fwd[0] * 13, self.y - fwd[1] * 13
        flick = 8.0 + 3.0 * math.sin(now * 0.09 + self.x * 0.1)
        tip = (ex - fwd[0] * flick, ey - fwd[1] * flick)
        pygame.draw.polygon(surface, (255, 95, 35), [tip, (ex + fwd[1] * 4, ey - fwd[0] * 4), (ex - fwd[1] * 4, ey + fwd[0] * 4)])
        pygame.draw.circle(surface, (255, 235, 150), (round(ex), round(ey)), 3)

        # Красные угловые скобы самонаведения вокруг ракеты — подсказка цели для сбития
        pulse = 15 + round(2 * math.sin(now * 0.02))
        cx, cy = self.rect.center
        for sx in (-1, 1):
            for sy in (-1, 1):
                px, py = cx + sx * pulse, cy + sy * pulse
                pygame.draw.line(surface, (255, 95, 95), (px - sx * 5, py), (px, py), 2)
                pygame.draw.line(surface, (255, 95, 95), (px, py - sy * 5), (px, py), 2)

        if 0 < self.hp < self.max_hp:
            bar = pygame.Rect(cx - 13, cy - pulse - 8, 26, 4)
            pygame.draw.rect(surface, (24, 10, 14), bar, border_radius=2)
            fw = round(bar.width * max(0.0, self.hp / max(1, self.max_hp)))
            if fw > 0:
                pygame.draw.rect(surface, (255, 120, 90), pygame.Rect(bar.x, bar.y, fw, 4), border_radius=2)


def draw_missile_lock_marker(
    surface: pygame.Surface,
    player,
    ratio: float,
    now: int,
) -> None:
    """Метка прицела на корабле игрока во время захвата цели линкором (сжимающиеся скобы и дуга захвата)."""
    from ..ui.fonts import draw_text

    ratio = max(0.0, min(1.0, ratio))
    cx, cy = player.rect.center
    locked = ratio >= 0.999

    # Внешний квадрат скоб сжимается к кораблю и перестаёт вращаться к концу захвата
    half = 62.0 - 24.0 * ratio
    rot = (1.0 - ratio) * (now * 0.0028 + 0.6)
    arm = 12.0 + 6.0 * ratio
    col = (255, 75, 85) if locked else (255, 165, 60)

    for k in range(4):
        ang = k * math.pi / 2.0 + rot + math.pi / 4.0
        # Угловые точки вокруг корабля с направлением «внутрь» к центру
        ux, uy = math.cos(ang), math.sin(ang)
        px, py = cx + ux * half * 1.32, cy + uy * half * 1.32
        sx = -1 if ux >= 0 else 1
        sy = -1 if uy >= 0 else 1
        p_corner = (round(px), round(py))
        p_h = (round(px + sx * arm), round(py))
        p_v = (round(px), round(py + sy * arm))
        pygame.draw.lines(surface, col, False, [p_h, p_corner, p_v], 3)

    # Дуга прогресса захвата вокруг корабля
    arc_rect = pygame.Rect(0, 0, round(half * 2), round(half * 2))
    arc_rect.center = (cx, cy)
    span = math.tau * max(0.06, ratio)
    pygame.draw.arc(surface, col, arc_rect, -math.pi / 2, -math.pi / 2 + span, 3)

    # Внутренние риски прицела
    inner = 22
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        pygame.draw.line(
            surface, col,
            (round(cx + dx * inner), round(cy + dy * inner)),
            (round(cx + dx * (inner + 8)), round(cy + dy * (inner + 8))),
            2,
        )

    label = "ЦЕЛЬ ЗАХВАЧЕНА!" if locked else "НАВЕДЕНИЕ РАКЕТ..."
    lcol = (255, 95, 105) if locked else (255, 200, 90)
    if locked and int(now // 120) % 2 == 0:
        lcol = (255, 170, 175)
    draw_text(surface, label, (cx, player.rect.top - 56), 15, lcol, bold=True, anchor="midtop", shadow=True)
