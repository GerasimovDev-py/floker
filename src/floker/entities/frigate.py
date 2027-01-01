"""Тяжёлый фрегат противника: щит 100 + корпус 100, две бортовые турели и ракеты по базе."""

from __future__ import annotations

import math
import random

import pygame

from ..constants import (
    BASE_HEIGHT,
    FRIGATE_BUFF_DROP_CHANCE,
    FOUNDATION_HEIGHT,
    FPS,
    FRIGATE_FIRST_WAVE,
    FRIGATE_HP_MAX,
    FRIGATE_KILL_CREDITS,
    FRIGATE_MISSILE_INTERVAL_MS,
    FRIGATE_SHIELD_MAX,
    FRIGATE_TURRET_BULLET_SPEED,
    FRIGATE_TURRET_DAMAGE,
    FRIGATE_TURRET_INTERVAL_MS,
)
from ..sprites import (
    get_enemy_frigate_sprite,
    get_frigate_turret_sprite,
    make_glow_texture,
)
from ..textures import blit_anim_frame
from .asteroid import Asteroid
from .enemy import EnemyBullet
from .missile import BaseMissile
from .player import Player

_SHIELD_GLOW: pygame.Surface | None = None
_FIRE_GLOW: pygame.Surface | None = None


def _wrap_angle(angle: float) -> float:
    return (angle + math.pi) % math.tau - math.pi


def _rotate_towards(current: float, target: float, max_step: float) -> float:
    diff = _wrap_angle(target - current)
    return _wrap_angle(current + max(-max_step, min(max_step, diff)))


def _intercept_time(rx: float, ry: float, vx: float, vy: float, speed: float) -> float:
    """Время до перехвата точки (rx,ry) при движении цели со скоростью (vx,vy)."""
    a = vx * vx + vy * vy - speed * speed
    b = 2.0 * (rx * vx + ry * vy)
    c = rx * rx + ry * ry
    if abs(a) < 1e-4:
        return max(0.0, -c / b) if b < -1e-4 else 0.0
    disc = b * b - 4.0 * a * c
    if disc < 0.0:
        return math.hypot(rx, ry) / max(1.0, speed)
    root = math.sqrt(disc)
    t1, t2 = (-b - root) / (2.0 * a), (-b + root) / (2.0 * a)
    positives = [t for t in (t1, t2) if t >= 0.0]
    return min(positives) if positives else 0.0


class EnemyFrigate:
    """Тяжёлый фрегат (с 10-й волны): усиленный энергощит, 2 следящие турели и ракетные шахты по базе."""

    is_frigate = True
    VISIBLE_ENGAGE_Y = 56.0  # корпус фрегата уже появился на экране и виден игроку
    HITBOX_SIZE = (90, 74)
    MOUNT_OFFSETS = ((-30.0, 2.0), (30.0, 2.0))
    SHIELD_RX = 80
    SHIELD_RY = 88

    def __init__(
        self,
        x: float,
        wave: int = FRIGATE_FIRST_WAVE,
        difficulty: str = "normal",
        anchor_rx: float | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.rng = rng or random.Random()
        disp = pygame.display.get_surface()
        sw = disp.get_width() if disp else 1920

        self.wave = wave
        self.difficulty = difficulty
        self.x = float(x)
        self.y = -105.0
        self.vx = 0.0
        self.vy = 195.0
        self.angle = math.pi / 2  # корпус смотрит носом вниз к базе
        self.anchor_rx = max(0.18, min(0.82, anchor_rx if anchor_rx is not None else self.rng.uniform(0.24, 0.76)))
        self.anchor_y_frac = self.rng.uniform(0.2, 0.8)
        self.phase_x = self.rng.uniform(0.0, math.tau)
        self.phase_y = self.rng.uniform(0.0, math.tau)
        self.combat_age = 0.0

        self.max_shield = FRIGATE_SHIELD_MAX
        self.shield = float(FRIGATE_SHIELD_MAX)
        self.max_hp = FRIGATE_HP_MAX
        self.hp = float(FRIGATE_HP_MAX)
        self.credit_reward = FRIGATE_KILL_CREDITS
        self.buff_drop_chance = FRIGATE_BUFF_DROP_CHANCE

        self.rect = pygame.Rect(0, 0, *self.HITBOX_SIZE)
        self.rect.center = (round(self.x), round(self.y))

        self.state = "entry"
        turret_mult = {"easy": 1.16, "normal": 1.0, "hard": 0.86}.get(difficulty, 1.0)
        self.turret_interval_ms = max(210, round(FRIGATE_TURRET_INTERVAL_MS * turret_mult))
        self.aim_jitter = {"easy": 0.055, "normal": 0.03, "hard": 0.015}.get(difficulty, 0.03)
        self.lead_factor = {"easy": 0.72, "normal": 0.86, "hard": 0.96}.get(difficulty, 0.86)
        self.turret_angles = [math.pi / 2, math.pi / 2]
        self.turret_next_shot = [0, 0]
        self._turrets_engaged = False
        self.turret_flash_until = [0, 0]

        self.missile_phase = False
        self.next_missile_at = 0
        self.missile_side = 1
        self.missile_bay_flash_until = 0
        self.missiles_launched = 0
        self.pending_missiles: list[BaseMissile] = []
        disp_surf = pygame.display.get_surface()
        self._sw = float(disp_surf.get_width() if disp_surf else 1920)
        self._base_target_y = float(disp_surf.get_height() if disp_surf else 1080) - BASE_HEIGHT - FOUNDATION_HEIGHT

        self.shield_hit_until = 0
        self.shield_hit_angle = math.pi / 2
        self.shield_hit_pos: tuple[float, float] = (self.x, self.y + self.SHIELD_RY)
        self.shield_break_until = 0
        self.hit_flash_until = 0
        self.hull_hit_until = 0
        self.hull_hit_pos: tuple[float, float] = (self.x, self.y)

        self.shots_fired = 0
        self.age_s = 0.0
        self._last_update_ms: int | None = None
        self._cached_deg: float | None = None
        self._rotated_sprite: pygame.Surface | None = None

    def collides_rect(self, other: pygame.Rect) -> bool:
        """Пока щит активен — попадание фиксируется на его внешнем контуре, затем по бронекорпусу."""
        dx, dy = other.centerx - self.x, other.centery - self.y
        if self.shield > 0.0:
            nx = dx / (self.SHIELD_RX + other.width * 0.35)
            ny = dy / (self.SHIELD_RY + other.height * 0.35)
            return nx * nx + ny * ny <= 1.0
        if abs(dx) > 90.0 or abs(dy) > 90.0:
            return False
        side_x, side_y = -math.sin(self.angle), math.cos(self.angle)
        fwd_x, fwd_y = math.cos(self.angle), math.sin(self.angle)
        lx = dx * side_x + dy * side_y
        ly = -(dx * fwd_x + dy * fwd_y)
        pad_x, pad_y = other.width * 0.5, other.height * 0.5
        return abs(lx) <= 46.0 + pad_x and (-54.0 - pad_y) <= ly <= (52.0 + pad_y)

    def _launch_salvo(self, target_list: list[BaseMissile], now: int) -> None:
        """Пускает пару ракет из двух бортовых шахт по двум участкам базы."""
        sw = max(200.0, self._sw)
        target_y = self._base_target_y
        for bay_lx, aim_dir in ((-32.0, -1.0), (32.0, 1.0)):
            bx, by = self._hull_point(bay_lx, -8.0)
            spread = aim_dir * self.rng.uniform(120.0, 210.0)
            target_x = max(55.0, min(sw - 55.0, self.x + spread))
            target_list.append(BaseMissile(bx, by, target_x, target_y, now))
            self.missiles_launched += 1
        self.missile_bay_flash_until = now + 420

    def _check_missile_phase(self, now: int) -> None:
        # Ракеты начинают летать сразу, как только у фрегата пропадает энергощит (а не по 50% корпуса)
        if not self.missile_phase and self.shield <= 0.0:
            self.missile_phase = True
            # Аварийный пуск срабатывает мгновенно в момент перехода половины HP:
            # даже если фрегат погибнет этим же шквалом, его ракеты уже вылетели и их надо сбивать.
            self._launch_salvo(self.pending_missiles, now)
            self.next_missile_at = now + FRIGATE_MISSILE_INTERVAL_MS

    def drain_missiles(self) -> list[BaseMissile]:
        out = self.pending_missiles
        self.pending_missiles = []
        return out

    def take_damage(
        self, amount: int, now: int, hit_pos: tuple[float, float] | None = None
    ) -> bool:
        """Урон сначала идёт в щит, затем в бронекорпус; как только щит падает — открывается ракетная фаза."""
        if amount <= 0 or self.hp <= 0:
            return self.hp <= 0
        hx, hy = hit_pos if hit_pos is not None else (self.x, self.y - 40)
        if self.shield > 0.0:
            prev_shield = self.shield
            self.shield = max(0.0, self.shield - amount)
            overflow = max(0.0, amount - prev_shield)
            if overflow > 0:
                self.hp = max(0.0, self.hp - overflow)
            self.shield_hit_angle = math.atan2(hy - self.y, hx - self.x)
            self.shield_hit_pos = (float(hx), float(hy))
            self.shield_hit_until = now + 240
            if self.shield <= 0.0:
                self.shield_break_until = now + 560
        else:
            self.hp = max(0.0, self.hp - amount)
            self.hit_flash_until = now + 110
            self.hull_hit_until = now + 220
            self.hull_hit_pos = (float(hx), float(hy))

        self._check_missile_phase(now)
        return self.hp <= 0

    def shift_time(self, delta_ms: int) -> None:
        if self.next_missile_at > 0:
            self.next_missile_at += delta_ms
        self.turret_next_shot = [t + delta_ms for t in self.turret_next_shot]
        for attr in (
            "shield_hit_until", "shield_break_until", "hit_flash_until",
            "hull_hit_until", "missile_bay_flash_until",
        ):
            val = getattr(self, attr)
            if val > 0:
                setattr(self, attr, val + delta_ms)
        self.turret_flash_until = [t + delta_ms if t > 0 else t for t in self.turret_flash_until]
        if self._last_update_ms is not None:
            self._last_update_ms += delta_ms

    def _hull_point(self, lx: float, ly: float) -> tuple[float, float]:
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))
        return (self.x + side[0] * lx - fwd[0] * ly, self.y + side[1] * lx - fwd[1] * ly)

    def _combat_bounds(self, sh: int) -> tuple[float, float]:
        y_min = max(280.0, sh * 0.31)
        y_max = max(y_min + 42.0, sh * 0.35)
        return y_min, min(y_max, sh * 0.40)

    def can_engage(self) -> bool:
        """Фрегат появился на экране и виден игроку — турели сразу открывают огонь, не дожидаясь подлёта к центру."""
        return self.state == "combat" or self.y >= self.VISIBLE_ENGAGE_Y

    def _mount_world(self, index: int) -> tuple[float, float]:
        lx, ly = self.MOUNT_OFFSETS[index]
        return self._hull_point(lx, ly)

    def _predict_player_point(self, mx: float, my: float, player: Player, sw: int, sh: int) -> tuple[float, float]:
        bullet_speed_px_s = FRIGATE_TURRET_BULLET_SPEED * FPS
        px, py = player.rect.center
        t = _intercept_time(px - mx, py - my, player.vx, player.vy, bullet_speed_px_s)
        t = max(0.0, min(1.5, t)) * self.lead_factor
        tx = max(12.0, min(sw - 12.0, px + player.vx * t))
        ty = max(12.0, min(sh - 12.0, py + player.vy * t))
        return tx, ty

    def update(
        self,
        now: int,
        player: Player,
        sw: int,
        sh: int,
        asteroids: list[Asteroid],
        other_enemies: list,
        missiles_out: list[BaseMissile] | None = None,
    ) -> list[EnemyBullet]:
        """Обновляет фрегат: подлёт, медленный манёвр, огонь двух турелей с упреждением и запуск ракет."""
        if self._last_update_ms is None:
            dt_s = 1.0 / FPS
        else:
            dt_s = min(0.06, max(0.0, (now - self._last_update_ms) / 1000.0))
        self._last_update_ms = now
        self.age_s += dt_s
        self._sw = float(sw)
        self._base_target_y = float(sh - BASE_HEIGHT - FOUNDATION_HEIGHT)

        y_min, y_max = self._combat_bounds(sh)
        anchor_x = max(95.0, min(sw - 95.0, self.anchor_rx * sw))
        anchor_y = y_min + self.anchor_y_frac * (y_max - y_min)

        if self.state == "entry":
            dx, dy = anchor_x - self.x, anchor_y - self.y
            dist = math.hypot(dx, dy)
            if dist < 42.0:
                self.state = "combat"
                self.combat_age = 0.0
            else:
                desired_speed = min(205.0, max(80.0, dist * 2.2))
                des_vx, des_vy = dx / dist * desired_speed, dy / dist * desired_speed
                blend = min(1.0, dt_s * 3.2)
                self.vx += (des_vx - self.vx) * blend
                self.vy += (des_vy - self.vy) * blend
                self.x += self.vx * dt_s
                self.y += self.vy * dt_s
                self.angle = _rotate_towards(self.angle, math.pi / 2 - max(-0.22, min(0.22, self.vx * 0.0012)), 2.4 * dt_s)
                self.x = max(75.0, min(sw - 75.0, self.x))
                self.y = min(y_max, self.y)

        shots: list[EnemyBullet] = []
        if self.state == "combat":
            self.combat_age += dt_s
            patrol_x = min(330.0, sw * 0.22)
            tx = anchor_x + math.sin(self.combat_age * 0.55 + self.phase_x) * patrol_x
            ty = anchor_y + math.sin(self.combat_age * 0.85 + self.phase_y) * min(26.0, (y_max - y_min) * 0.35)
            des_vx, des_vy = (tx - self.x) * 2.0, (ty - self.y) * 2.0

            for other in other_enemies:
                if other is self or other.hp <= 0:
                    continue
                odx, ody = self.x - other.x, self.y - other.y
                od = math.hypot(odx, ody)
                if 1.0 < od < 150.0:
                    push = (150.0 - od) * 2.5
                    des_vx += odx / od * push
                    des_vy += ody / od * push

            max_speed = 125.0 * (1.0 + min(0.25, max(0, self.wave - FRIGATE_FIRST_WAVE) * 0.02))
            sp = math.hypot(des_vx, des_vy)
            if sp > max_speed:
                des_vx, des_vy = des_vx / sp * max_speed, des_vy / sp * max_speed
            blend = min(1.0, dt_s * 3.5)
            self.vx += (des_vx - self.vx) * blend
            self.vy += (des_vy - self.vy) * blend
            self.x += self.vx * dt_s
            self.y += self.vy * dt_s
            self.x = max(76.0, min(sw - 76.0, self.x))
            self.y = max(y_min - 10.0, min(y_max + 16.0, self.y))

            hull_target_angle = math.pi / 2 - max(-0.26, min(0.26, self.vx * 0.0016))
            self.angle = _rotate_towards(self.angle, hull_target_angle, 2.0 * dt_s)

        # Две независимые бортовые турели стреляют сразу, как только фрегат виден на экране (даже на подлёте)
        if self.can_engage():
            if not self._turrets_engaged:
                self._turrets_engaged = True
                if self.turret_next_shot == [0, 0]:
                    self.turret_next_shot = [now + 200, now + 200 + self.turret_interval_ms // 2]
            for i in range(2):
                mx, my = self._mount_world(i)
                aim_x, aim_y = self._predict_player_point(mx, my, player, sw, sh)
                des_turret_ang = math.atan2(aim_y - my, aim_x - mx)
                self.turret_angles[i] = _rotate_towards(self.turret_angles[i], des_turret_ang, 7.5 * dt_s)

                if now >= self.turret_next_shot[i]:
                    err = abs(_wrap_angle(des_turret_ang - self.turret_angles[i]))
                    if err < 0.42:
                        jitter = self.rng.uniform(-self.aim_jitter, self.aim_jitter)
                        a = self.turret_angles[i] + jitter
                        bx = mx + math.cos(self.turret_angles[i]) * 21.0
                        by = my + math.sin(self.turret_angles[i]) * 21.0
                        shots.append(EnemyBullet(bx, by, (math.cos(a), math.sin(a)),
                                                 damage=FRIGATE_TURRET_DAMAGE, speed=FRIGATE_TURRET_BULLET_SPEED))
                        self.shots_fired += 1
                        self.turret_flash_until[i] = now + 45
                        self.turret_next_shot[i] = now + self.turret_interval_ms
                    else:
                        self.turret_next_shot[i] = now + 60

        # После снятия щита фрегат регулярно запускает по паре ракет из обеих шахт в сторону базы
        self._check_missile_phase(now)
        if (
            self.missile_phase
            and self.can_engage()
            and missiles_out is not None
            and now >= self.next_missile_at
        ):
            self._launch_salvo(missiles_out, now)
            self.next_missile_at = now + FRIGATE_MISSILE_INTERVAL_MS

        self.rect.center = (round(self.x), round(self.y))
        return shots

    def draw(self, surface: pygame.Surface, now: int | None = None) -> None:
        now = pygame.time.get_ticks() if now is None else now

        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))
        deg = -math.degrees(self.angle) - 90

        # Три реактивных сопла: кадровая анимация пламени из спрайт-листа
        thr_scale = 1.08 if self.state == "entry" else 0.78
        for lx, ly in ((-10.0, 50.0), (10.0, 50.0), (0.0, 54.0)):
            ex, ey = self._hull_point(lx, ly)
            if not blit_anim_frame(surface, "frigate_thruster", self.age_s * 26.0 + lx * 0.5, (ex, ey),
                                   rot_deg=deg, use_pivot=True, scale=thr_scale):
                fl = (25.0 + 5.0 * math.sin(self.age_s * 37.0 + lx)) * (1.0 if self.state == "entry" else 0.72)
                tip = (ex - fwd[0] * fl, ey - fwd[1] * fl)
                pygame.draw.polygon(surface, (245, 110, 20), [
                    tip, (ex + side[0] * 6, ey + side[1] * 6), (ex - side[0] * 6, ey - side[1] * 6)
                ])
                mid = (ex - fwd[0] * fl * 0.6, ey - fwd[1] * fl * 0.6)
                pygame.draw.polygon(surface, (255, 236, 130), [
                    mid, (ex + side[0] * 3.2, ey + side[1] * 3.2), (ex - side[0] * 3.2, ey - side[1] * 3.2)
                ])

        if self._rotated_sprite is None or self._cached_deg is None or abs(deg - self._cached_deg) > 0.7:
            self._rotated_sprite = pygame.transform.rotozoom(get_enemy_frigate_sprite(), deg, 1.0)
            self._cached_deg = deg
        img = self._rotated_sprite
        if now < self.hit_flash_until:
            img = img.copy()
            img.fill((135, 85, 80, 0), special_flags=pygame.BLEND_RGB_ADD)
        surface.blit(img, img.get_rect(center=(round(self.x), round(self.y))))

        # Дым и огонь на повреждённом корпусе (ниже половины HP) — спрайт-анимации
        if 0 < self.hp <= self.max_hp * 0.5:
            fx, fy = self._hull_point(22.0, 12.0)
            if not blit_anim_frame(surface, "damage_fire", now // 55, (fx, fy), rot_deg=deg, use_pivot=True):
                pygame.draw.circle(surface, (255, 120, 30), (round(fx + 3 * math.sin(now * 0.03)), round(fy)), 5)
                pygame.draw.circle(surface, (255, 225, 120), (round(fx), round(fy)), 2)
            smoke_frame = ((now * 0.03) % 12.0) / 12.0 * 8
            if not blit_anim_frame(surface, "smoke_puff", smoke_frame, (fx, fy - 8)):
                smoke_off = (now * 0.03) % 12.0
                pygame.draw.circle(surface, (65, 60, 64), (round(fx + smoke_off * 0.3), round(fy - smoke_off)), max(2, round(7 - smoke_off * 0.2)))

        # Ракетные шахты: подсвечиваются оранжевым перед пуском и при активной ракетной фазе
        if self.missile_phase or now < self.missile_bay_flash_until:
            active_glow = now < self.missile_bay_flash_until
            for i, lx in enumerate((-30.0, 30.0)):
                mx, my = self._hull_point(lx, -8.0)
                if not blit_anim_frame(surface, "missile_bay", now // 80 + i * 2, (mx, my),
                                       rot_deg=deg, use_pivot=True, alpha=255 if active_glow else 125):
                    col = (255, 175, 50) if active_glow else (200, 70, 40)
                    pygame.draw.rect(surface, col, (round(mx - 5), round(my - 3), 10, 6), border_radius=2)
                    if active_glow:
                        pygame.draw.circle(surface, (255, 220, 130), (round(mx), round(my)), 3)

        # Две вращающиеся на стволах бортовые турели поверх корпуса
        turret_base = get_frigate_turret_sprite()
        for i in range(2):
            mx, my = self._mount_world(i)
            ta = self.turret_angles[i]
            trot = pygame.transform.rotozoom(turret_base, -math.degrees(ta) - 90, 1.0)
            surface.blit(trot, trot.get_rect(center=(round(mx), round(my))))
            remain = self.turret_next_shot[i] - now
            if 0 <= remain <= 70 and self.can_engage():
                gx, gy = mx + math.cos(ta) * 20, my + math.sin(ta) * 20
                if not blit_anim_frame(surface, "enemy_charge", 1, (gx, gy), scale=0.35, additive=True):
                    pygame.draw.circle(surface, (255, 90, 105), (round(gx), round(gy)), 3)
            if now < self.turret_flash_until[i]:
                gx, gy = mx + math.cos(ta) * 22, my + math.sin(ta) * 22
                if not blit_anim_frame(surface, "muzzle_enemy", 1, (gx, gy),
                                       rot_deg=-math.degrees(ta) - 90, use_pivot=True, scale=0.8):
                    pygame.draw.circle(surface, (255, 215, 225), (round(gx), round(gy)), 4)

        # Внешние признаки попадания по корпусу (когда щит уже снят): искры в точке удара
        if now < self.hull_hit_until:
            hx, hy = self.hull_hit_pos
            fade = (self.hull_hit_until - now) / 220.0
            if not blit_anim_frame(surface, "hit_spark", (1.0 - fade) * 8, (hx, hy)):
                pygame.draw.circle(surface, (255, 150, 40), (round(hx), round(hy)), max(3, round(12 * fade)))

        # Энергетический щит: спрайтовые анимации вращающихся дуг, вспышки удара и разрушения
        cx, cy = round(self.x), round(self.y)
        if self.shield > 0 or now < self.shield_break_until:
            ratio = self.shield / max(1.0, self.max_shield)
            shield_drawn = False
            if self.shield > 0:
                rot_off = now * 0.00055
                frame_idx = ((rot_off % math.tau) / math.tau) * 16
                low_hp_alpha = (175 + round(60 * math.sin(now * 0.03))) if ratio <= 0.3 else None
                shield_drawn = blit_anim_frame(
                    surface, "shield_spin", frame_idx, (cx, cy), alpha=low_hp_alpha
                )
                if shield_drawn and now < self.shield_hit_until:
                    p = max(0.0, min(1.0, (self.shield_hit_until - now) / 240.0))
                    if not blit_anim_frame(surface, "shield_hit", (1.0 - p) * 8, (cx, cy),
                                           rot_deg=-math.degrees(self.shield_hit_angle) - 90):
                        hx, hy = round(self.shield_hit_pos[0]), round(self.shield_hit_pos[1])
                        pygame.draw.circle(surface, (185, 248, 255), (hx, hy), max(4, round(24 * p)), width=2)
                elif not shield_drawn:
                    lw, lh = int(self.SHIELD_RX * 3.3), int(self.SHIELD_RY * 3.3)
                    lcx, lcy = lw // 2, lh // 2
                    sh_surf = pygame.Surface((lw, lh), pygame.SRCALPHA)
                    base_alpha = 22 + round(14 * math.sin(now * 0.003)) + (26 if now < self.shield_hit_until else 0)
                    pygame.draw.ellipse(sh_surf, (55, 175, 255, max(10, base_alpha)),
                                        (lcx - self.SHIELD_RX, lcy - self.SHIELD_RY, self.SHIELD_RX * 2, self.SHIELD_RY * 2))
                    pygame.draw.ellipse(sh_surf, (95, 220, 255, 105),
                                        (lcx - self.SHIELD_RX, lcy - self.SHIELD_RY, self.SHIELD_RX * 2, self.SHIELD_RY * 2), width=2)
                    surface.blit(sh_surf, (cx - lcx, cy - lcy))

            if self.shield <= 0 and now < self.shield_break_until:
                p = max(0.0, min(1.0, 1.0 - (self.shield_break_until - now) / 560.0))
                if not blit_anim_frame(surface, "shield_break", p * 12, (cx, cy)):
                    lw, lh = int(self.SHIELD_RX * 3.3), int(self.SHIELD_RY * 3.3)
                    sh_surf = pygame.Surface((lw, lh), pygame.SRCALPHA)
                    pygame.draw.circle(sh_surf, (135, 230, 255, round(230 * (1 - p))), (lw // 2, lh // 2), round(80 + 30 * p), width=3)
                    surface.blit(sh_surf, (cx - lw // 2, cy - lh // 2))

        # Полоски щита (голубая) и корпуса (красная) строго над щитом — всегда читаются
        bar_x = cx - 48
        top_y = cy - self.SHIELD_RY - 22
        pygame.draw.rect(surface, (12, 18, 30), (bar_x - 2, top_y - 2, 100, 19), border_radius=3)
        s_bar = pygame.Rect(bar_x, top_y, 96, 6)
        h_bar = pygame.Rect(bar_x, top_y + 8, 96, 7)
        pygame.draw.rect(surface, (22, 38, 52), s_bar, border_radius=2)
        pygame.draw.rect(surface, (22, 14, 22), h_bar, border_radius=2)
        sw_fill = round(s_bar.width * max(0.0, self.shield / max(1.0, self.max_shield)))
        hw_fill = round(h_bar.width * max(0.0, self.hp / max(1.0, self.max_hp)))
        if sw_fill > 0:
            pygame.draw.rect(surface, (95, 220, 255), pygame.Rect(s_bar.x, s_bar.y, sw_fill, s_bar.height), border_radius=2)
        if hw_fill > 0:
            hcol = (245, 80, 70) if self.hp > 50 else (255, 45, 55)
            pygame.draw.rect(surface, hcol, pygame.Rect(h_bar.x, h_bar.y, hw_fill, h_bar.height), border_radius=2)
