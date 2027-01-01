"""Вражеские лёгкие истребители: подлёт к середине, манёвры и стрельба по кораблю игрока."""

from __future__ import annotations

import math
import random

import pygame

from ..constants import (
    ENEMY_BULLET_DAMAGE,
    ENEMY_BULLET_SPEED,
    ENEMY_BUFF_DROP_CHANCE,
    ENEMY_CHARGE_MS,
    ENEMY_ENTRY_SPEED,
    ENEMY_FIRE_INTERVAL_MS,
    ENEMY_FIRST_WAVE,
    ENEMY_KILL_CREDITS,
    ENEMY_LIGHT_HP,
    ENEMY_LIGHT_HP_PER_WAVE,
    ENEMY_STRAFE_SPEED,
    ENEMY_TURN_SPEED,
    MIN_ENEMY_FIRE_INTERVAL_MS,
    WIDTH,
    HEIGHT,
)
from ..sprites import get_enemy_bolt_sprite, get_enemy_light_sprite, make_glow_texture
from ..textures import blit_anim_frame, blit_surface_pivot, get_scaled_texture, get_texture
from .asteroid import Asteroid
from .player import Player

_ENGINE_GLOW: pygame.Surface | None = None
_GUN_GLOW: pygame.Surface | None = None


def _wrap_angle(angle: float) -> float:
    return (angle + math.pi) % math.tau - math.pi


def _rotate_towards(current: float, target: float, max_step: float) -> float:
    diff = _wrap_angle(target - current)
    return _wrap_angle(current + max(-max_step, min(max_step, diff)))


class EnemyBullet:
    """Красно-малиновый энергетический снаряд противника."""

    def __init__(
        self,
        center_x: float,
        center_y: float,
        direction: tuple[float, float],
        damage: int = ENEMY_BULLET_DAMAGE,
        speed: float = ENEMY_BULLET_SPEED,
    ) -> None:
        self.x = float(center_x)
        self.y = float(center_y)
        self.vx = direction[0] * speed
        self.vy = direction[1] * speed
        self.damage = damage
        self.rect = pygame.Rect(0, 0, 12, 12)
        self.rect.center = (round(self.x), round(self.y))
        self.trail: list[tuple[int, int]] = []

    def update(self) -> None:
        self.x += self.vx
        self.y += self.vy
        self.rect.center = (round(self.x), round(self.y))
        self.trail.append(self.rect.center)
        if len(self.trail) > 7:
            self.trail.pop(0)

    def is_offscreen(self, width: int, height: int) -> bool:
        return self.rect.right < -20 or self.rect.left > width + 20 or self.rect.bottom < -20 or self.rect.top > height + 20

    def draw(self, surface: pygame.Surface) -> None:
        for i, pt in enumerate(self.trail):
            ratio = (i + 1) / max(1, len(self.trail))
            r = max(1, round(5 * ratio))
            pygame.draw.circle(surface, (95, 12, 38), pt, r + 2)
            pygame.draw.circle(surface, (185, 25, 65), pt, r)
        angle_deg = math.degrees(math.atan2(self.vy, self.vx))
        bolt = get_enemy_bolt_sprite(angle_deg)
        surface.blit(bolt, bolt.get_rect(center=self.rect.center), special_flags=pygame.BLEND_RGB_ADD)


class EnemyFighter:
    """Лёгкий истребитель со стилем модели `example_enemy_light.png`.

    Состояния:
      * `entry`  — подлетает сверху к средней зоне поля и плавно гасит скорость;
      * `combat` — маневрирует по плавной траектории с уклонением и стреляет залпами по игроку.
    """

    HITBOX_SIZE = (38, 50)
    is_frigate = False
    VISIBLE_ENGAGE_Y = 30.0  # центр корабля опустился ниже верхней кромки — игрок его уже видит

    def __init__(
        self,
        x: float,
        wave: int = ENEMY_FIRST_WAVE,
        difficulty: str = "normal",
        anchor_rx: float | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.rng = rng or random.Random()
        disp = pygame.display.get_surface()
        sw = disp.get_width() if disp else WIDTH

        self.wave = wave
        self.difficulty = difficulty
        self.x = float(x)
        self.y = -58.0
        self.vx = 0.0
        self.vy = ENEMY_ENTRY_SPEED * 0.75
        self.anchor_rx = max(0.16, min(0.84, anchor_rx if anchor_rx is not None else self.rng.uniform(0.2, 0.8)))
        self.anchor_y_frac = self.rng.uniform(0.15, 0.88)

        bonus_lvl = max(0, wave - ENEMY_FIRST_WAVE)
        self.max_hp = ENEMY_LIGHT_HP + ENEMY_LIGHT_HP_PER_WAVE * bonus_lvl
        self.hp = self.max_hp
        self.credit_reward = ENEMY_KILL_CREDITS
        self.buff_drop_chance = ENEMY_BUFF_DROP_CHANCE

        self.rect = pygame.Rect(0, 0, *self.HITBOX_SIZE)
        self.rect.center = (round(self.x), round(self.y))

        self.state = "entry"
        self.angle = math.pi / 2  # нос смотрит вниз по курсу подлёта
        self.aim_angle = math.pi / 2
        self.age_s = 0.0
        self.combat_age = 0.0
        self.phase_x = self.rng.uniform(0.0, math.tau)
        self.phase_y = self.rng.uniform(0.0, math.tau)
        self.freq_x = self.rng.uniform(0.95, 1.45)
        self.freq_y = self.rng.uniform(1.6, 2.35)
        self.patrol_scale = self.rng.uniform(0.85, 1.15)
        self.speed_scale = min(1.28, 1.0 + 0.035 * bonus_lvl)

        diff_fire_mult = {"easy": 1.18, "normal": 1.0, "hard": 0.85}.get(difficulty, 1.0)
        self.fire_interval_ms = max(
            MIN_ENEMY_FIRE_INTERVAL_MS,
            round(ENEMY_FIRE_INTERVAL_MS * diff_fire_mult) - min(300, bonus_lvl * 35),
        )
        self.aim_jitter = {"easy": 0.11, "normal": 0.07, "hard": 0.035}.get(difficulty, 0.07)

        self.next_shot_at = 0
        self._shot_timer_started = False
        self.charging = False
        self.charge_ratio = 0.0
        self.hit_flash_until = 0
        self.muzzle_flash_until = 0
        self.evade_until = 0
        self.evade_sign = 1.0
        self.shots_fired = 0
        self._last_update_ms: int | None = None
        self._cached_deg: float | None = None
        self._rotated_sprite: pygame.Surface | None = None

    def collides_rect(self, other: pygame.Rect) -> bool:
        """Проверка попадания в повёрнутый хитбокс корпуса (длина от носа до сопла + ширина крыльев)."""
        dx = other.centerx - self.x
        dy = other.centery - self.y
        if abs(dx) > 68.0 or abs(dy) > 68.0:
            return False
        side_x, side_y = -math.sin(self.angle), math.cos(self.angle)
        fwd_x, fwd_y = math.cos(self.angle), math.sin(self.angle)
        lx = dx * side_x + dy * side_y
        ly = -(dx * fwd_x + dy * fwd_y)
        pad_x = other.width * 0.5
        pad_y = other.height * 0.5
        return abs(lx) <= 20.0 + pad_x and (-42.0 - pad_y) <= ly <= (35.0 + pad_y)

    def take_damage(
        self, amount: int, now: int, hit_pos: tuple[float, float] | None = None
    ) -> bool:
        """Наносит урон; попадание заставляет истребитель резко уклоняться."""
        self.hp -= amount
        self.hit_flash_until = now + 110
        if self.hp > 0:
            self.evade_until = now + 360
            self.evade_sign = self.rng.choice((-1.0, 1.0))
        return self.hp <= 0

    def shift_time(self, delta_ms: int) -> None:
        """Сдвигает таймеры при паузе, чтобы враг не выпал залп мгновенно после снятия паузы."""
        if self.next_shot_at > 0:
            self.next_shot_at += delta_ms
        for attr in ("hit_flash_until", "muzzle_flash_until", "evade_until"):
            value = getattr(self, attr)
            if value > 0:
                setattr(self, attr, value + delta_ms)
        if self._last_update_ms is not None:
            self._last_update_ms += delta_ms

    def _local_to_world(self, lx: float, ly: float) -> tuple[float, float]:
        """Локальная точка (lx — вбок, отрицательный ly — к носу) в мировые координаты."""
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))
        return (self.x + side[0] * lx - fwd[0] * ly, self.y + side[1] * lx - fwd[1] * ly)

    def _combat_bounds(self, sh: int) -> tuple[float, float]:
        y_min = max(232.0, sh * 0.32)
        y_max = max(y_min + 45.0, sh * 0.46)
        return y_min, min(y_max, sh * 0.52)

    def can_engage(self) -> bool:
        """Истребитель появился на экране и игрок его видит — сразу открывает огонь, не долетая до середины."""
        return self.state == "combat" or self.y >= self.VISIBLE_ENGAGE_Y

    def update(
        self,
        now: int,
        player: Player,
        sw: int,
        sh: int,
        asteroids: list[Asteroid],
        other_enemies: list[EnemyFighter],
    ) -> list[EnemyBullet]:
        """Обновляет ИИ и движение. Возвращает снаряды, выпущенные в этом кадре."""
        if self._last_update_ms is None:
            dt_s = 1.0 / 75.0
        else:
            dt_s = min(0.06, max(0.0, (now - self._last_update_ms) / 1000.0))
        self._last_update_ms = now
        self.age_s += dt_s
        self.charging = False
        self.charge_ratio = 0.0

        y_min, y_max = self._combat_bounds(sh)
        anchor_x = max(44.0, min(sw - 44.0, self.anchor_rx * sw))
        anchor_y = y_min + self.anchor_y_frac * (y_max - y_min)

        if self.state == "entry":
            dx, dy = anchor_x - self.x, anchor_y - self.y
            dist = math.hypot(dx, dy)
            if dist < 36.0:
                self.state = "combat"
                self.combat_age = 0.0
            else:
                desired_speed = min(ENEMY_ENTRY_SPEED, max(95.0, dist * 2.6))
                des_vx, des_vy = dx / dist * desired_speed, dy / dist * desired_speed
                blend = min(1.0, dt_s * 4.5)
                self.vx += (des_vx - self.vx) * blend
                self.vy += (des_vy - self.vy) * blend
                self.x += self.vx * dt_s
                self.y += self.vy * dt_s
                if math.hypot(self.vx, self.vy) > 10 and not self.can_engage():
                    vel_angle = math.atan2(self.vy, self.vx)
                    self.angle = _rotate_towards(self.angle, vel_angle, ENEMY_TURN_SPEED * 1.2 * dt_s)
                self.x = max(32.0, min(sw - 32.0, self.x))
                self.y = min(y_max, self.y)

        if self.state == "combat":
            self.combat_age += dt_s
            patrol_x = min(255.0, sw * 0.165) * self.patrol_scale
            tx = anchor_x + math.sin(self.combat_age * self.freq_x + self.phase_x) * patrol_x
            ty = anchor_y + math.sin(self.combat_age * self.freq_y + self.phase_y) * min(48.0, (y_max - y_min) * 0.3)

            evading = now < self.evade_until
            if evading:
                tx += self.evade_sign * 125.0

            des_vx = (tx - self.x) * 2.6
            des_vy = (ty - self.y) * 2.6

            # Обтекание падающих астероидов, чтобы истребители не врезались в камни как статичные мишени
            for a in asteroids:
                adx, ady = self.x - a.rect.centerx, self.y - a.rect.centery
                adist = math.hypot(adx, ady)
                safe = 80.0 + a.rect.width * 0.35
                if 1.0 < adist < safe:
                    push = (safe - adist) * 3.0
                    des_vx += adx / adist * push
                    des_vy += ady / adist * push * 0.7

            # Взаимное расхождение соседних истребителей, чтобы звено не сливалось в одну точку
            for other in other_enemies:
                if other is self or other.hp <= 0:
                    continue
                odx, ody = self.x - other.x, self.y - other.y
                odist = math.hypot(odx, ody)
                if 1.0 < odist < 95.0:
                    push = (95.0 - odist) * 4.0
                    des_vx += odx / odist * push
                    des_vy += ody / odist * push

            max_speed = ENEMY_STRAFE_SPEED * self.speed_scale * (1.45 if evading else 1.0)
            speed = math.hypot(des_vx, des_vy)
            if speed > max_speed:
                des_vx = des_vx / speed * max_speed
                des_vy = des_vy / speed * max_speed

            blend = min(1.0, dt_s * 6.0)
            self.vx += (des_vx - self.vx) * blend
            self.vy += (des_vy - self.vy) * blend
            self.x += self.vx * dt_s
            self.y += self.vy * dt_s

            low_y, high_y = y_min - 14.0, y_max + 22.0
            if self.x < 34.0:
                self.x, self.vx = 34.0, abs(self.vx) * 0.5
            elif self.x > sw - 34.0:
                self.x, self.vx = sw - 34.0, -abs(self.vx) * 0.5
            if self.y < low_y:
                self.y, self.vy = low_y, abs(self.vy) * 0.5
            elif self.y > high_y:
                self.y, self.vy = high_y, -abs(self.vy) * 0.5

        # Наведение и стрельба начинаются сразу, как только враг появился на экране (не ждём полёта к середине)
        if self.can_engage():
            if not self._shot_timer_started:
                self._shot_timer_started = True
                if self.next_shot_at <= 0:
                    self.next_shot_at = now + self.rng.randint(240, 420)

            aim_angle = math.atan2(player.rect.centery - self.y, player.rect.centerx - self.x)
            self.aim_angle = aim_angle
            self.angle = _rotate_towards(self.angle, aim_angle, ENEMY_TURN_SPEED * dt_s)
            aim_error = abs(_wrap_angle(aim_angle - self.angle))

            remain_ms = self.next_shot_at - now
            if 0 <= remain_ms <= ENEMY_CHARGE_MS:
                self.charging = True
                self.charge_ratio = max(0.0, min(1.0, 1.0 - remain_ms / ENEMY_CHARGE_MS))

            if now >= self.next_shot_at:
                if aim_error < 0.5:
                    angle_speed = ENEMY_BULLET_SPEED * min(1.22, 1.0 + 0.02 * max(0, self.wave - ENEMY_FIRST_WAVE))
                    bullets: list[EnemyBullet] = []
                    base_ang = math.atan2(player.rect.centery - self.y, player.rect.centerx - self.x)
                    for side_idx, lx in enumerate((-16.0, 16.0)):
                        mx, my = self._local_to_world(lx, -8.0)
                        jitter = self.rng.uniform(-self.aim_jitter, self.aim_jitter)
                        spread = (side_idx - 0.5) * 0.025
                        a = base_ang + jitter + spread
                        bullets.append(EnemyBullet(mx, my, (math.cos(a), math.sin(a)), speed=angle_speed))
                    self.shots_fired += 1
                    self.muzzle_flash_until = now + 65
                    self.charging = False
                    self.charge_ratio = 0.0
                    self.next_shot_at = now + self.fire_interval_ms + self.rng.randint(-160, 180)
                    self.rect.center = (round(self.x), round(self.y))
                    return bullets
                # Нос ещё доворачивается к игроку — подождём наведения
                self.next_shot_at = now + 120

        self.rect.center = (round(self.x), round(self.y))
        return []

    def draw(self, surface: pygame.Surface, now: int | None = None) -> None:
        global _ENGINE_GLOW, _GUN_GLOW
        now = pygame.time.get_ticks() if now is None else now
        if _ENGINE_GLOW is None:
            _ENGINE_GLOW = make_glow_texture(32, (255, 135, 30))
        if _GUN_GLOW is None:
            _GUN_GLOW = make_glow_texture(18, (255, 45, 85))

        cx, cy = self.x, self.y
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))

        # Жёлто-оранжевое реактивное пламя из спрайт-листа (носовая часть вверх, сопло в pivot)
        deg = -math.degrees(self.angle) - 90
        ex, ey = self._local_to_world(0.0, 35.0)
        plume_scale = 1.18 if self.state == "entry" else 0.85
        if not blit_anim_frame(surface, "enemy_thruster", self.age_s * 28.0, (ex, ey),
                               rot_deg=deg, use_pivot=True, scale=plume_scale):
            flicker = 0.88 + 0.2 * math.sin(self.age_s * 43.0) + 0.08 * math.sin(self.age_s * 71.0)
            plume_len = (29.0 if self.state == "entry" else 18.0) * flicker
            tip = (ex - fwd[0] * plume_len, ey - fwd[1] * plume_len)
            inner_tip = (ex - fwd[0] * plume_len * 0.58, ey - fwd[1] * plume_len * 0.58)
            left = (ex + side[0] * 6.0, ey + side[1] * 6.0)
            right = (ex - side[0] * 6.0, ey - side[1] * 6.0)
            pygame.draw.polygon(surface, (240, 110, 20), [tip, left, right])
            mid_l = (ex + side[0] * 4.0, ey + side[1] * 4.0)
            mid_r = (ex - side[0] * 4.0, ey - side[1] * 4.0)
            mid_tip = (ex - fwd[0] * plume_len * 0.82, ey - fwd[1] * plume_len * 0.82)
            pygame.draw.polygon(surface, (255, 210, 50), [mid_tip, mid_l, mid_r])
            pygame.draw.polygon(surface, (255, 248, 195), [(inner_tip), (ex + side[0] * 2.2, ey + side[1] * 2.2), (ex - side[0] * 2.2, ey - side[1] * 2.2)])
            glow = get_scaled_texture("glows/enemy_engine_glow.png", 44, 44, alpha=False) or pygame.transform.smoothscale(_ENGINE_GLOW, (44, 44))
            surface.blit(glow, glow.get_rect(center=(round(ex), round(ey))), special_flags=pygame.BLEND_RGB_ADD)

        # Маленькие холодные сопла бокового маневрового двигателя при интенсивном стрейфе
        if self.state == "combat" and abs(self.vx) > 115.0:
            puff_side = -1.0 if self.vx > 0 else 1.0
            for idx_p, sy in enumerate((8.0, 18.0)):
                bx, by = self._local_to_world(puff_side * 22.0, sy)
                if not blit_anim_frame(surface, "maneuver_puff", int(now // 45) + idx_p, (bx, by)):
                    pygame.draw.circle(surface, (120, 220, 255), (round(bx), round(by)), 2)

        if self._rotated_sprite is None or self._cached_deg is None or abs(deg - self._cached_deg) > 0.7:
            self._rotated_sprite = pygame.transform.rotozoom(get_enemy_light_sprite(), deg, 1.0)
            self._cached_deg = deg
        img = self._rotated_sprite
        if now < self.hit_flash_until:
            img = img.copy()
            img.fill((120, 70, 75, 0), special_flags=pygame.BLEND_RGB_ADD)
        surface.blit(img, img.get_rect(center=(round(cx), round(cy))))

        # Накопление заряда на орудиях и короткий телеграф прицеливания перед залпом
        if self.charging:
            charge_frame = self.charge_ratio * 7.99
            for lx in (-16.0, 16.0):
                gx, gy = self._local_to_world(lx, -10.0)
                if not blit_anim_frame(surface, "enemy_charge", charge_frame, (gx, gy), additive=True):
                    r = round(18 + self.charge_ratio * 14)
                    gs = pygame.transform.smoothscale(_GUN_GLOW, (r * 2, r * 2))
                    surface.blit(gs, gs.get_rect(center=(round(gx), round(gy))), special_flags=pygame.BLEND_RGB_ADD)
                    pygame.draw.circle(surface, (255, 95, 120), (round(gx), round(gy)), max(2, round(2 + self.charge_ratio * 3)))
            aim_dir = (math.cos(self.aim_angle), math.sin(self.aim_angle))
            mx, my = self._local_to_world(0.0, -12.0)
            tele_tex = get_texture("projectiles/telegraph_beam.png", alpha=False)
            if tele_tex is not None:
                start_p = (mx + aim_dir[0] * 26.0, my + aim_dir[1] * 26.0)
                blit_surface_pivot(
                    surface, tele_tex, (0.0, tele_tex.get_height() / 2.0), start_p,
                    rot_deg=-math.degrees(self.aim_angle), additive=True,
                    alpha=round(255 * (0.4 + 0.6 * self.charge_ratio)),
                )
            else:
                tele_col = (round(60 + 150 * self.charge_ratio), round(20 + 25 * self.charge_ratio), 48)
                for step in range(2, 8):
                    d0 = step * 22.0
                    d1 = d0 + 10.0
                    p0 = (mx + aim_dir[0] * d0, my + aim_dir[1] * d0)
                    p1 = (mx + aim_dir[0] * d1, my + aim_dir[1] * d1)
                    pygame.draw.line(surface, tele_col, p0, p1, 1)

        if now < self.muzzle_flash_until:
            flash_progress = max(0.0, min(0.999, 1.0 - (self.muzzle_flash_until - now) / 65.0))
            for lx in (-16.0, 16.0):
                mx, my = self._local_to_world(lx, -10.0)
                if not blit_anim_frame(surface, "muzzle_enemy", flash_progress * 6, (mx, my),
                                       rot_deg=deg, use_pivot=True):
                    pygame.draw.circle(surface, (255, 210, 220), (round(mx), round(my)), 5)
                    pygame.draw.circle(surface, (255, 75, 110), (round(mx), round(my)), 8, width=2)

        # Маленький индикатор прочности появляется только у повреждённого истребителя
        if 0 < self.hp < self.max_hp:
            bar = pygame.Rect(round(cx - 21), round(cy - 49), 42, 5)
            pygame.draw.rect(surface, (18, 14, 24), bar, border_radius=2)
            fill_w = round(bar.width * max(0.0, self.hp / self.max_hp))
            if fill_w > 0:
                pygame.draw.rect(surface, (240, 62, 80), pygame.Rect(bar.x, bar.y, fill_w, bar.height), border_radius=2)
