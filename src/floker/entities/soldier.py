"""Боец «Оперативной группы»: патрулирует фундамент базы и стреляет по астероидам и кораблям врага."""

from __future__ import annotations

import math
import random

import pygame

from ..constants import (
    BULLET_SPEED,
    FPS,
    SOLDIER_BULLET_DAMAGE,
    SOLDIER_BULLET_SPEED_MULT,
    SOLDIER_FIRE_INTERVAL_MS,
    SOLDIER_PATROL_SPEED,
    SOLDIER_RANGE,
)
from ..sprites import get_soldier_rifle_sprite, get_soldier_sprite
from ..textures import blit_anim_frame, get_animation, get_texture
from .asteroid import Asteroid
from .bullet import Bullet

_RIFLE_ROT_CACHE: dict[int, pygame.Surface] = {}


def _intercept_t(rx: float, ry: float, vx: float, vy: float, speed: float) -> float:
    """Время перехвата цели (px/кадр), летящей по дуге/вертикали с упреждением."""
    a = vx * vx + vy * vy - speed * speed
    b = 2.0 * (rx * vx + ry * vy)
    c = rx * rx + ry * ry
    if abs(a) < 1e-4:
        return max(0.0, -c / b) if b < -1e-4 else 0.0
    disc = b * b - 4.0 * a * c
    if disc < 0.0:
        return math.hypot(rx, ry) / max(1.0, speed)
    root = math.sqrt(disc)
    roots = [t for t in ((-b - root) / (2.0 * a), (-b + root) / (2.0 * a)) if t >= 0.0]
    return min(roots) if roots else math.hypot(rx, ry) / max(1.0, speed)


class Soldier:
    SPRITE_H = 49
    # Точка хвата рукой относительно центра тела и геометрия ствола (без нарисованных «палок»)
    HAND_DX = 9.5
    HAND_DY = -7.0

    def __init__(self, index: int, initial_x: float, rng: random.Random | None = None) -> None:
        self.index = index
        self.rng = rng or random.Random()
        self.x = float(initial_x)
        self.lane_offset = self.rng.uniform(-1.0, 3.0)
        self.patrol_target_x = self.x + (200.0 if index % 2 == 0 else -200.0)
        self.next_patrol_at = 0
        self.age_s = self.rng.uniform(0.0, 5.0)
        self.walk_phase = self.rng.uniform(0.0, 1.0)
        self.aim_angle = -math.pi / 2
        self.rifle_angle = -math.pi / 2
        self.facing_left = False
        self.recoil = 0.0
        self.last_shot = -SOLDIER_FIRE_INTERVAL_MS + index * 53
        self.flash_until = 0
        self._last_update_ms: int | None = None
        self.shots_fired = 0

    def shift_time(self, delta_ms: int) -> None:
        self.last_shot += delta_ms
        if self.next_patrol_at > 0:
            self.next_patrol_at += delta_ms
        if self.flash_until > 0:
            self.flash_until += delta_ms
        if self._last_update_ms is not None:
            self._last_update_ms += delta_ms

    def _center_y(self, deck_top: int) -> float:
        return deck_top - self.SPRITE_H / 2 + 2.0 + self.lane_offset

    def _muzzle_geometry(self, center_y: float) -> tuple[float, float, float, float]:
        """Возвращает (hx, hy) хвата в руке и (mx, my) точного среза дула вдоль вектора ствола."""
        hx = self.x + (-self.HAND_DX if self.facing_left else self.HAND_DX)
        hy = center_y + self.HAND_DY
        return self._muzzle_from_hand(hx, hy)

    def _muzzle_from_hand(self, hx: float, hy: float) -> tuple[float, float, float, float]:
        rifle = get_soldier_rifle_sprite()
        rw, rh = rifle.get_width(), rifle.get_height()
        piv_x, piv_y = rw * 0.2027, rh * 0.52

        phi = self.rifle_angle
        # Откат ствола в момент выстрела отодвигает дуло назад вдоль линии самого ствола (не вертикальной палки)
        reach = max(6.0, (rw - 1 - piv_x) - self.recoil * 2.2)
        # Мировая точка дула: от хвата вперёд вдоль угла ствола на вылет цевья от точки хвата
        mx = hx + math.cos(phi) * reach
        my = hy + math.sin(phi) * reach
        return hx, hy, mx, my

    def _blit_rifle(self, surface: pygame.Surface, hx: float, hy: float) -> None:
        rifle = get_soldier_rifle_sprite()
        rw, rh = rifle.get_width(), rifle.get_height()
        piv_x, piv_y = rw * 0.2027, rh * 0.52
        phi = self.rifle_angle

        key = round(math.degrees(phi) / 2.0) * 2
        rot = _RIFLE_ROT_CACHE.get(key)
        if rot is None:
            rot = pygame.transform.rotozoom(rifle, -float(key), 1.0)
            if len(_RIFLE_ROT_CACHE) > 360:
                _RIFLE_ROT_CACHE.clear()
            _RIFLE_ROT_CACHE[key] = rot

        phi_r = math.radians(key)
        # Центр хвата со сдвигом отката назад вдоль ствола
        back = self.recoil * 2.2
        hx_r = hx - math.cos(phi) * back
        hy_r = hy - math.sin(phi) * back
        local_ox, local_oy = piv_x - rw / 2.0, piv_y - rh / 2.0
        off_x = local_ox * math.cos(phi_r) - local_oy * math.sin(phi_r)
        off_y = local_ox * math.sin(phi_r) + local_oy * math.cos(phi_r)
        tx = hx_r - off_x - rot.get_width() / 2.0
        ty = hy_r - off_y - rot.get_height() / 2.0
        surface.blit(rot, (round(tx), round(ty)))

    def _choose_patrol_point(self, now: int, sw: int) -> None:
        margin = 30.0
        lo, hi = margin, max(margin + 1.0, sw - margin)
        target = self.rng.uniform(lo, hi)
        for _ in range(4):
            if abs(target - self.x) >= sw * 0.30:
                break
            target = self.rng.uniform(lo, hi)
        if abs(target - self.x) < sw * 0.20:
            target = lo if self.x > (lo + hi) / 2 else hi
        self.patrol_target_x = max(lo, min(hi, target))
        self.next_patrol_at = now + self.rng.randint(4200, 7800)

    def update(
        self,
        now: int,
        sw: int,
        deck_top: int,
        asteroids: list[Asteroid],
        enemies: list | None = None,
    ) -> Bullet | None:
        if self._last_update_ms is None:
            dt_s = 1.0 / 75.0
        else:
            dt_s = min(0.06, max(0.0, (now - self._last_update_ms) / 1000.0))
        self._last_update_ms = now
        self.age_s += dt_s
        self.recoil = max(0.0, self.recoil - dt_s * 8.0)

        if now >= self.next_patrol_at:
            self._choose_patrol_point(now, sw)

        margin = 28.0
        tx = max(margin, min(sw - margin, self.patrol_target_x))
        dx = tx - self.x
        prev_x = self.x
        step = SOLDIER_PATROL_SPEED * dt_s
        if abs(dx) <= step:
            self.x = tx
        else:
            self.x += math.copysign(step, dx)
        self.x = max(margin, min(sw - margin, self.x))
        # Фаза шага продвигается на реально пройденную дистанцию — ноги перебирают в темпе движения
        walk_anim = get_animation("soldier_walk")
        stride_px = walk_anim.get("stride_px", 17.33) if walk_anim else 17.33
        moved_px = abs(self.x - prev_x)
        self.walk_phase = (self.walk_phase + moved_px / max(1.0, stride_px)) % 1.0
        center_y = self._center_y(deck_top)

        # Цели — астероиды и вражеские корабли в радиусе обстрела. Астероиды у самой базы в приоритете,
        # в остальных случаях бойцы охотно ведут огонь по кораблям противника.
        best = None
        best_score = -10**9
        for a in asteroids:
            if a.rect.centery > deck_top - 12:
                continue
            dist = math.hypot(a.rect.centerx - self.x, a.rect.centery - center_y)
            if dist <= SOLDIER_RANGE and a.rect.centery > best_score:
                best_score = float(a.rect.centery)
                best = a

        for e in (enemies or []):
            if getattr(e, "hp", 1) <= 0 or getattr(e, "alive", True) is False:
                continue
            ecx, ecy = e.rect.center
            if ecy > deck_top - 20:
                continue
            dist = math.hypot(ecx - self.x, ecy - center_y)
            score = ecy + 110.0
            if dist <= SOLDIER_RANGE and score > best_score:
                best_score = score
                best = e

        bullet_speed = BULLET_SPEED * SOLDIER_BULLET_SPEED_MULT
        if best is not None:
            # Сторону корпуса выбираем по направлению на цель, дуло разворачиваем к точке перехвата
            self.facing_left = best.rect.centerx < self.x - 1
            hx = self.x + (-self.HAND_DX if self.facing_left else self.HAND_DX)
            hy = center_y + self.HAND_DY
            rx, ry = best.rect.centerx - hx, best.rect.centery - hy
            if hasattr(best, "speed"):
                # Астероид падает вертикально, его скорость задана в px/кадр
                tvx, tvy = 0.0, float(best.speed)
            else:
                # Корабли хранят скорость в px/с — переводим в px/кадр для расчёта упреждения
                tvx = float(getattr(best, "vx", 0.0)) / FPS
                tvy = float(getattr(best, "vy", 0.0)) / FPS
            t_hit = max(0.0, min(90.0, _intercept_t(rx, ry, tvx, tvy, bullet_speed)))
            pred_x = best.rect.centerx + tvx * t_hit
            pred_y = best.rect.centery + tvy * t_hit
            aim = math.atan2(pred_y - hy, pred_x - hx)
            self.aim_angle = aim
            # Дуло смотрит точно вдоль расчётного вектора выстрела, без отдельной вертикальной линии
            self.rifle_angle = aim
        else:
            self.rifle_angle = -math.pi / 2
            self.aim_angle = self.rifle_angle
            if abs(dx) > 6:
                self.facing_left = dx < 0

        if best is not None and now - self.last_shot >= SOLDIER_FIRE_INTERVAL_MS:
            self.recoil = 1.0  # пуля и вспышка на этом кадре стартуют ровно из откинутого дула
            _, _, mx, my = self._muzzle_geometry(center_y)
            a = self.aim_angle + self.rng.uniform(-0.012, 0.012)
            self.last_shot = now
            self.flash_until = now + 55
            self.shots_fired += 1
            return Bullet(mx, my, (math.cos(a), math.sin(a)),
                          damage=SOLDIER_BULLET_DAMAGE, speed_mult=SOLDIER_BULLET_SPEED_MULT)
        return None

    def draw(self, surface: pygame.Surface, deck_top: int, now: int) -> None:
        moving = abs(self.patrol_target_x - self.x) > 8.0
        base_cy = self._center_y(deck_top)
        anim_name = "soldier_walk_left" if self.facing_left else "soldier_walk"
        walk_anim = get_animation(anim_name)

        shadow = get_texture("units/soldier_shadow.png")
        if shadow is not None:
            surface.blit(shadow, (round(self.x - 12), deck_top))
        else:
            pygame.draw.ellipse(surface, (12, 16, 24), (round(self.x - 9), round(deck_top), 18, 5))

        if walk_anim is not None and moving:
            count = len(walk_anim["frames"])
            frame_idx = int(self.walk_phase * count) % count
            blit_anim_frame(surface, anim_name, frame_idx, (self.x, base_cy), use_pivot=True)
            if "hand_dx" in walk_anim and "hand_dy" in walk_anim:
                hx = self.x + walk_anim["hand_dx"][frame_idx]
                hy = base_cy + walk_anim["hand_dy"][frame_idx]
                _, _, mx, my = self._muzzle_from_hand(hx, hy)
            else:
                hx, hy, mx, my = self._muzzle_geometry(base_cy)
        else:
            body_img = get_soldier_sprite(self.facing_left)
            surface.blit(body_img, body_img.get_rect(center=(round(self.x), round(base_cy))))
            hx, hy, mx, my = self._muzzle_geometry(base_cy)

        # Винтовка в руках с учётом смещения хвата в кадрах шага
        self._blit_rifle(surface, hx, hy)

        if now < self.flash_until:
            deg = -math.degrees(self.rifle_angle) - 90
            flash_progress = max(0.0, min(0.999, 1.0 - (self.flash_until - now) / 55.0))
            if not blit_anim_frame(surface, "muzzle_soldier", flash_progress * 6, (mx, my),
                                   rot_deg=deg, use_pivot=True):
                fwd = (math.cos(self.rifle_angle), math.sin(self.rifle_angle))
                side = (-math.sin(self.rifle_angle), math.cos(self.rifle_angle))
                tip = (mx + fwd[0] * 9.0, my + fwd[1] * 9.0)
                left = (mx + side[0] * 3.2, my + side[1] * 3.2)
                right = (mx - side[0] * 3.2, my - side[1] * 3.2)
                pygame.draw.polygon(surface, (255, 150, 35), [tip, left, right])
                inner = (mx + fwd[0] * 5.0, my + fwd[1] * 5.0)
                pygame.draw.circle(surface, (255, 240, 175), (round(mx), round(my)), 2)
                pygame.draw.line(surface, (255, 245, 200), (round(mx), round(my)), (round(inner[0]), round(inner[1])), 2)
