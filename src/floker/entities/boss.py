"""Босс финальной волны: огромный линкор-дредноут с 6 очерёдными турелями и 2 дронами непробиваемого поля."""

from __future__ import annotations

import math

import pygame

from ..constants import (
    BOSS_COMBAT_SPEED,
    BOSS_DRONE_HP,
    BOSS_DRONE_OFFSET_X,
    BOSS_DRONE_OFFSET_Y,
    BOSS_DRONE_RADIUS,
    BOSS_FIELD_RX,
    BOSS_FIELD_RY,
    BOSS_HITBOX_SIZE,
    BOSS_HOMING_FIRST_DELAY_MS,
    BOSS_HOMING_INTERVAL_MS,
    BOSS_HOMING_LAUNCH_BATCH,
    BOSS_HOMING_LAUNCH_STEP_MS,
    BOSS_HOMING_MISSILE_COUNT,
    BOSS_MISSILE_LOCK_MS,
    BOSS_MAX_HP,
    FPS,
    BOSS_SPRITE_H,
    BOSS_SPRITE_W,
    BOSS_TARGET_Y_FRAC,
    BOSS_TURRET_BULLET_SPEED,
    BOSS_TURRET_DAMAGE,
    BOSS_TURRET_INTERVAL_MS,
    BOSS_TURRET_SIZE,
    BOSS_TURRET_TURN_SPEED,
    BOSS_DRONE_RESPAWN_MS,
)
from ..sprites import get_frigate_turret_sprite
from ..textures import blit_anim_frame, get_texture
from .enemy import EnemyBullet
from .missile import HomingMissile

_BOSS_HULL_CACHE: pygame.Surface | None = None
_TURRET_SCALED_CACHE: pygame.Surface | None = None


def _wrap_angle(angle: float) -> float:
    return (angle + math.pi) % math.tau - math.pi


def _rotate_towards(current: float, target: float, max_step: float) -> float:
    diff = _wrap_angle(target - current)
    return _wrap_angle(current + max(-max_step, min(max_step, diff)))


def _intercept_time(rx: float, ry: float, vx: float, vy: float, speed: float) -> float:
    """Точное время перехвата движущейся цели снарядом заданной скорости (квадратное уравнение)."""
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


def _get_boss_hull() -> pygame.Surface:
    global _BOSS_HULL_CACHE
    if _BOSS_HULL_CACHE is None:
        tex = get_texture("ships/boss_dreadnought.png")
        if tex is not None:
            _BOSS_HULL_CACHE = tex
        else:
            from ..sprites import build_boss_dreadnought_sprite
            _BOSS_HULL_CACHE = build_boss_dreadnought_sprite(512, 544)
    return _BOSS_HULL_CACHE


class ShieldDrone:
    """Круглый дрон-генератор непробиваемого поля. Пока жив хотя бы один — поле держится."""

    def __init__(self, index: int, x: float, y: float) -> None:
        self.index = index
        self.max_hp = BOSS_DRONE_HP
        self.hp = float(BOSS_DRONE_HP)
        self.x = float(x)
        self.y = float(y)
        self.alive = True
        self.hit_flash_until = 0
        self.rect = pygame.Rect(0, 0, BOSS_DRONE_RADIUS * 2 - 6, BOSS_DRONE_RADIUS * 2 - 6)
        self.rect.center = (round(self.x), round(self.y))
        self.shield = 0  # для совместимости логики турелей базы

    def take_damage(self, amount: int, now: int | None = None, hit_pos=None) -> bool:
        self.hp = max(0.0, self.hp - amount)
        if now is not None:
            self.hit_flash_until = now + 110
        if self.hp <= 0:
            self.alive = False
        return not self.alive

    def draw(self, surface: pygame.Surface, now: int) -> None:
        if not self.alive:
            return
        cx, cy = self.x, self.y
        if not blit_anim_frame(surface, "boss_drone_spin", now // 45, (cx, cy)):
            pygame.draw.circle(surface, (62, 54, 90), (round(cx), round(cy)), BOSS_DRONE_RADIUS)
            pygame.draw.circle(surface, (195, 95, 255), (round(cx), round(cy)), 10)
        if now < self.hit_flash_until:
            pygame.draw.circle(surface, (255, 225, 255), (round(cx), round(cy)), BOSS_DRONE_RADIUS - 4, width=2)

        # Шкала прочности генератора над дроном — игрок видит, сколько осталось сбить
        bw = 48
        bar = pygame.Rect(round(cx - bw / 2), round(cy - BOSS_DRONE_RADIUS - 14), bw, 5)
        pygame.draw.rect(surface, (18, 10, 30), bar, border_radius=2)
        fw = round(bar.width * max(0.0, self.hp / self.max_hp))
        if fw > 0:
            pygame.draw.rect(surface, (225, 95, 255), pygame.Rect(bar.x, bar.y, fw, bar.height), border_radius=2)


class EnemyDreadnought:
    """Линкор финальной (15-й) волны: 6 турелей, стреляющих по очереди, и 2 дрона защитного поля."""

    is_boss = True
    is_frigate = False
    MOUNT_OFFSETS = ((-60.0, -48.0), (-66.0, 2.0), (-58.0, 52.0), (60.0, -48.0), (66.0, 2.0), (58.0, 52.0))
    NOZZLE_OFFSETS = ((-26.0, 109.0), (-10.0, 109.0), (10.0, 109.0), (26.0, 109.0))
    HOMING_BAY_OFFSETS = ((-76.0, -62.0), (76.0, -62.0), (-84.0, -12.0), (84.0, -12.0), (-72.0, 38.0), (72.0, 38.0))
    SHIELD_RX = BOSS_FIELD_RX

    def __init__(self, x: float, sw: int, sh: int) -> None:
        self.x = float(x)
        self.y = float(-BOSS_SPRITE_H * 0.5 - 30.0)
        self.vx = 0.0
        self.vy = 0.0
        self.target_y = sh * BOSS_TARGET_Y_FRAC
        self.angle = math.pi / 2  # нос смотрит вниз к игроку и базе
        self.max_hp = BOSS_MAX_HP
        self.hp = float(BOSS_MAX_HP)
        self.shield = 0.0
        self.rect = pygame.Rect(0, 0, *BOSS_HITBOX_SIZE)
        self.rect.center = (round(self.x), round(self.y))

        self.state = "cutscene"
        self.age_s = 0.0
        self.combat_age = 0.0
        self._last_update_ms: int | None = None
        self.hit_flash_until = 0

        self.turret_angles = [math.pi / 2] * 6
        self.turret_flash_until = [0] * 6
        self.fire_index = 0
        self.next_turret_shot = 0

        # Два дронов-генераторов поля
        self.drones = [
            ShieldDrone(0, self.x - BOSS_DRONE_OFFSET_X, self.y + BOSS_DRONE_OFFSET_Y),
            ShieldDrone(1, self.x + BOSS_DRONE_OFFSET_X, self.y + BOSS_DRONE_OFFSET_Y),
        ]
        self._deploy_progress = 0.0  # 0 — выходят из шахт, 1 — заняли позицию перед полем
        self.field_break_until = 0
        self._field_collapse_done = False
        self.field_impacts: list[tuple[float, float, int]] = []
        self._rot_cache: dict[int, pygame.Surface] = {}
        self.credit_reward = 150
        self.drone_respawn_at = 0  # момент времени (мс) вылета новой пары дронов после снятия поля

        # Атака самонаводящимися ракетами: idle -> locking (метка + звук) -> launching (рой ракет на игрока)
        self.missile_attack_state = "idle"
        self.missile_lock_started_at = 0
        self.missile_lock_until = 0
        self.next_missile_attack_at = 0
        self.missiles_left_to_launch = 0
        self.next_missile_launch_at = 0
        self.homing_launch_index = 0
        self.pending_homing_missiles: list[HomingMissile] = []

    # ---------- Свойства поля и геометрия ----------

    @property
    def field_active(self) -> bool:
        """Поле существует, пока жив хотя бы один дрон (нужно уничтожить ОБОИХ дронов)."""
        return any(d.alive and d.hp > 0 for d in self.drones)

    @property
    def drones_left(self) -> int:
        return sum(1 for d in self.drones if d.alive and d.hp > 0)

    @property
    def missile_lock_active(self) -> bool:
        """Идёт ли сейчас фаза захвата цели под ракеты самонаведения (на игроке видна метка)."""
        return self.missile_attack_state == "locking"

    def missile_lock_ratio(self, now: int) -> float:
        """Прогресс захвата цели от 0 до 1."""
        if self.missile_attack_state != "locking":
            return 1.0 if self.missile_attack_state == "launching" else 0.0
        span = max(1, self.missile_lock_until - self.missile_lock_started_at)
        return max(0.0, min(1.0, (now - self.missile_lock_started_at) / span))

    def drain_homing_missiles(self) -> list[HomingMissile]:
        """Забирает ракеты самонаведения, выпущенные боссом с прошлого забора."""
        out = self.pending_homing_missiles
        self.pending_homing_missiles = []
        return out

    def _local_to_world(self, lx: float, ly: float) -> tuple[float, float]:
        """Как у фрегата: lx — вбок вдоль корпуса, отрицательный ly — к носу."""
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))
        return (self.x + side[0] * lx - fwd[0] * ly, self.y + side[1] * lx - fwd[1] * ly)

    def turret_world(self, index: int) -> tuple[float, float]:
        lx, ly = self.MOUNT_OFFSETS[index]
        return self._local_to_world(lx, ly)

    def _drone_target_pos(self, index: int) -> tuple[float, float]:
        sign = -1.0 if index == 0 else 1.0
        bob = math.sin(self.age_s * 2.6 + index * math.pi) * 6.0
        lx = sign * BOSS_DRONE_OFFSET_X * (0.45 + 0.55 * self._deploy_progress)
        ly = -(BOSS_DRONE_OFFSET_Y * (0.35 + 0.65 * self._deploy_progress))
        wx, wy = self._local_to_world(lx, ly)
        return wx, wy + bob

    def point_in_field(self, x: float, y: float, pad: float = 0.0) -> bool:
        nx = (x - self.x) / (BOSS_FIELD_RX + pad)
        ny = (y - self.y) / (BOSS_FIELD_RY + pad)
        return nx * nx + ny * ny <= 1.0

    def point_in_hull(self, x: float, y: float, pad: float = 0.0) -> bool:
        dx, dy = x - self.x, y - self.y
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))
        lx = dx * side[0] + dy * side[1]
        ly = dx * fwd[0] + dy * fwd[1]
        return abs(lx) <= (BOSS_HITBOX_SIZE[0] / 2 + pad) and abs(ly) <= (BOSS_HITBOX_SIZE[1] / 2 + pad)

    def collides_rect(self, other: pygame.Rect) -> bool:
        return self.point_in_hull(other.centerx, other.centery, max(other.width, other.height) * 0.35)

    def collides_drone(self, x: float, y: float, pad: float = 0.0) -> ShieldDrone | None:
        for d in self.drones:
            if not (d.alive and d.hp > 0):
                continue
            if math.hypot(x - d.x, y - d.y) <= BOSS_DRONE_RADIUS + pad:
                return d
        return None

    # ---------- Урон и события поля ----------

    def take_damage(self, amount: int, now: int, hit_pos=None) -> bool:
        """Пока держится поле дронов, урон по линкору равен нулю (поле непробиваемо)."""
        if self.field_active:
            if hit_pos is not None:
                self.register_field_impact(hit_pos[0], hit_pos[1], now)
            return False
        self.hp = max(0.0, self.hp - amount)
        self.hit_flash_until = now + 100
        return self.hp <= 0

    def register_field_impact(self, x: float, y: float, now: int) -> None:
        self.field_impacts.append((float(x), float(y), now + 250))
        if len(self.field_impacts) > 14:
            self.field_impacts = self.field_impacts[-14:]

    def on_drone_killed(self, now: int) -> bool:
        """Вызывается при гибели дрона. Возвращает True в момент полного снятия поля (смерть 2-го дрона)."""
        if not self.field_active and not self._field_collapse_done:
            self._field_collapse_done = True
            self.field_break_until = now + 780
            # Через BOSS_DRONE_RESPAWN_MS линкор выпускает новую пару дронов
            self.drone_respawn_at = now + BOSS_DRONE_RESPAWN_MS
            return True
        return False

    def respawn_drones(self, now: int) -> None:
        """Создаёт новую пару дронов с полным HP; они вылетают из шахт на боевые позиции и ставят поле."""
        self.drones = [
            ShieldDrone(0, self.x - BOSS_DRONE_OFFSET_X * 0.35, self.y + 60.0),
            ShieldDrone(1, self.x + BOSS_DRONE_OFFSET_X * 0.35, self.y + 60.0),
        ]
        self._deploy_progress = 0.0
        self._field_collapse_done = False
        self.drone_respawn_at = 0
        self.field_break_until = 0

    def drone_respawn_remaining_ms(self, now: int) -> int:
        """Сколько миллисекунд осталось до вылета новой пары дронов (0, если поле уже активно)."""
        if self.field_active or not self.drone_respawn_at:
            return 0
        return max(0, self.drone_respawn_at - now)

    def start_combat(self, now: int) -> None:
        self.state = "combat"
        self.y = self.target_y
        self.combat_age = 0.0
        self._deploy_progress = 1.0
        self.next_turret_shot = now + 450
        self.missile_attack_state = "idle"
        self.pending_homing_missiles.clear()
        self.next_missile_attack_at = now + BOSS_HOMING_FIRST_DELAY_MS
        self.rect.center = (round(self.x), round(self.y))
        for i, d in enumerate(self.drones):
            if d.alive:
                d.x, d.y = self._drone_target_pos(i)
                d.rect.center = (round(d.x), round(d.y))

    def shift_time(self, delta_ms: int) -> None:
        self.hit_flash_until += delta_ms if self.hit_flash_until else 0
        self.turret_flash_until = [t + delta_ms if t else t for t in self.turret_flash_until]
        if self.next_turret_shot:
            self.next_turret_shot += delta_ms
        if self.field_break_until:
            self.field_break_until += delta_ms
        if self.drone_respawn_at:
            self.drone_respawn_at += delta_ms
        if self.next_missile_attack_at:
            self.next_missile_attack_at += delta_ms
        if self.missile_attack_state == "locking":
            self.missile_lock_started_at += delta_ms
            self.missile_lock_until += delta_ms
        if self.next_missile_launch_at:
            self.next_missile_launch_at += delta_ms
        if self._last_update_ms is not None:
            self._last_update_ms += delta_ms

    # ---------- Логика боя ----------

    def update_cutscene(self, dt_s: float, deploy_target: float) -> None:
        """Во время обзора дроны плавно выдвигаются перед линкором из шахт в боевую позицию."""
        self.age_s += dt_s
        self._deploy_progress += (deploy_target - self._deploy_progress) * min(1.0, dt_s * 2.5)
        for i, d in enumerate(self.drones):
            # Позиции дронов в кат-сцене строго привязаны к корпусу (не плывут при скачках времени кадра)
            tx, ty = self._drone_target_pos(i)
            d.x, d.y = tx, ty
            d.rect.center = (round(d.x), round(d.y))
        for i in range(6):
            mx, my = self.turret_world(i)
            self.turret_angles[i] = math.pi / 2 + math.sin(self.age_s * 1.3 + i) * 0.12
        self.rect.center = (round(self.x), round(self.y))

    def _turret_desired_angle(
        self,
        index: int,
        px: float,
        py: float,
        vx: float,
        vy: float,
        bullet_px_s: float,
        mount_pos: tuple[float, float] | None = None,
    ) -> float:
        """Точный угол наведения с аналитическим упреждением скорости цели (точка перехвата снаряда)."""
        mx, my = mount_pos if mount_pos is not None else self.turret_world(index)
        speed = max(1.0, bullet_px_s)
        t_lead = max(0.0, min(1.5, _intercept_time(px - mx, py - my, vx, vy, speed)))
        aim_x = px + vx * t_lead
        aim_y = py + vy * t_lead
        return math.atan2(aim_y - my, aim_x - mx)

    def update(self, now: int, player, sw: int, sh: int) -> list[EnemyBullet]:
        if self._last_update_ms is None:
            dt_s = 1.0 / 75.0
        else:
            dt_s = min(0.06, max(0.0, (now - self._last_update_ms) / 1000.0))
        self._last_update_ms = now
        self.age_s += dt_s
        self.combat_age += dt_s
        self._deploy_progress = min(1.0, self._deploy_progress + dt_s * 2.2)

        # Через заданное время после уничтожения предыдущей пары выпускаем новых дронов из линкора
        if not self.field_active and self.drone_respawn_at and now >= self.drone_respawn_at and self.hp > 0:
            self.respawn_drones(now)

        # Медленное величественное патрулирование в верхней трети экрана
        target_x = sw * 0.5 + math.sin(self.combat_age * 0.36) * min(270.0, sw * 0.14)
        target_y = sh * BOSS_TARGET_Y_FRAC + math.sin(self.combat_age * 0.55) * 16.0
        des_vx = (target_x - self.x) * 1.4
        des_vy = (target_y - self.y) * 1.4
        sp = math.hypot(des_vx, des_vy)
        if sp > BOSS_COMBAT_SPEED:
            des_vx, des_vy = des_vx / sp * BOSS_COMBAT_SPEED, des_vy / sp * BOSS_COMBAT_SPEED
        blend = min(1.0, dt_s * 2.5)
        self.vx += (des_vx - self.vx) * blend
        self.vy += (des_vy - self.vy) * blend
        self.x += self.vx * dt_s
        self.y += self.vy * dt_s
        self.x = max(120.0, min(sw - 120.0, self.x))
        self.y = max(110.0, min(sh * 0.44, self.y))
        hull_target = math.pi / 2 - max(-0.16, min(0.16, self.vx * 0.0013))
        self.angle = _rotate_towards(self.angle, hull_target, 0.9 * dt_s)
        self.rect.center = (round(self.x), round(self.y))

        # Позиции дронов перед боссом
        for i, d in enumerate(self.drones):
            if not d.alive:
                continue
            tx, ty = self._drone_target_pos(i)
            d.x += (tx - d.x) * min(1.0, dt_s * 10.0)
            d.y += (ty - d.y) * min(1.0, dt_s * 10.0)
            d.rect.center = (round(d.x), round(d.y))

        # Наведение всех 6 турелей с полным баллистическим упреждением движения цели
        bullet_px_s = BOSS_TURRET_BULLET_SPEED * FPS
        px, py = player.rect.center
        for i in range(6):
            mx, my = self.turret_world(i)
            des_ang = self._turret_desired_angle(i, px, py, player.vx, player.vy, bullet_px_s, (mx, my))
            self.turret_angles[i] = _rotate_towards(self.turret_angles[i], des_ang, BOSS_TURRET_TURN_SPEED * dt_s)

        # Спецатака линкора: захват цели под ракеты самонаведения и пуск роя ракет за игроком
        self._update_homing_attack(now, player)

        # Почерёдная стрельба турель за турелью (0 -> 1 -> 2 -> 3 -> 4 -> 5 -> 0)
        shots: list[EnemyBullet] = []
        if now >= self.next_turret_shot:
            i = self.fire_index % 6
            mx, my = self.turret_world(i)
            ta = self.turret_angles[i]
            des_ang = self._turret_desired_angle(i, px, py, player.vx, player.vy, bullet_px_s, (mx, my))
            # Повышенная точность: стреляем строго в точку перехвата и только при мелкой ошибке доводки (~3.4°)
            err = abs(_wrap_angle(des_ang - ta))
            if err < 0.06:
                jitter = 0.0025 * math.sin(self.age_s * 31.0 + i * 2.1)
                a = des_ang + jitter
                bx = mx + math.cos(a) * 25.0
                by = my + math.sin(a) * 25.0
                shots.append(EnemyBullet(bx, by, (math.cos(a), math.sin(a)),
                                         damage=BOSS_TURRET_DAMAGE, speed=BOSS_TURRET_BULLET_SPEED))
                self.turret_flash_until[i] = now + 60
                self.fire_index = (self.fire_index + 1) % 6
                self.next_turret_shot = now + BOSS_TURRET_INTERVAL_MS
            else:
                # Турель ещё доворачивается — короткая проверка и стреляем именно ей (очерёдность сохраняется)
                self.next_turret_shot = now + 25
        return shots

    def _update_homing_attack(self, now: int, player) -> None:
        """Машина состояний роя ракет: наведение (метка на игроке + звук), затем серийный пуск ракет."""
        if self.hp <= 0:
            return
        if self.missile_attack_state == "idle":
            if self.next_missile_attack_at and now >= self.next_missile_attack_at:
                self.missile_attack_state = "locking"
                self.missile_lock_started_at = now
                self.missile_lock_until = now + BOSS_MISSILE_LOCK_MS
        elif self.missile_attack_state == "locking":
            if now >= self.missile_lock_until:
                self.missile_attack_state = "launching"
                self.missiles_left_to_launch = BOSS_HOMING_MISSILE_COUNT
                self.next_missile_launch_at = now
        elif self.missile_attack_state == "launching":
            if now >= self.next_missile_launch_at and self.missiles_left_to_launch > 0:
                batch = min(BOSS_HOMING_LAUNCH_BATCH, self.missiles_left_to_launch)
                for _ in range(batch):
                    lx, ly = self.HOMING_BAY_OFFSETS[self.homing_launch_index % len(self.HOMING_BAY_OFFSETS)]
                    bx, by = self._local_to_world(lx, ly)
                    aim = math.atan2(player.rect.centery - by, player.rect.centerx - bx)
                    # Веерный старт из шахт с последующим доворотом строго на игрока
                    fan = ((self.homing_launch_index % 6) - 2.5) * 0.24
                    self.homing_launch_index += 1
                    self.pending_homing_missiles.append(
                        HomingMissile(bx, by, aim + fan)
                    )
                self.missiles_left_to_launch -= batch
                self.next_missile_launch_at = now + BOSS_HOMING_LAUNCH_STEP_MS
                if self.missiles_left_to_launch <= 0:
                    self.missile_attack_state = "idle"
                    self.next_missile_attack_at = now + BOSS_HOMING_INTERVAL_MS

    # ---------- Отрисовка ----------

    def draw(self, surface: pygame.Surface, now: int, include_drones: bool = True, show_drone_hp: bool = True) -> None:
        deg_hull = -math.degrees(self.angle) - 90

        # Четыре мощных реактивных сопла с покадровым пламенем из спрайт-листа
        for k, (lx, ly) in enumerate(self.NOZZLE_OFFSETS):
            ex, ey = self._local_to_world(lx, ly)
            if not blit_anim_frame(surface, "enemy_thruster", now // 34 + k * 2, (ex, ey),
                                   rot_deg=deg_hull, use_pivot=True, scale=1.4):
                pygame.draw.circle(surface, (255, 170, 40), (round(ex), round(ey)), 8)

        # Корпус линкора (кэшированный поворот)
        key_deg = round(deg_hull)
        rot = self._rot_cache.get(key_deg)
        if rot is None:
            if len(self._rot_cache) > 120:
                self._rot_cache.clear()
            hull = _get_boss_hull()
            # Источник HD 512×544 масштабируем до визуальных 256×272 (ровно 2× фрегата) — чёткий без размытия
            scale_draw = (BOSS_SPRITE_W * 1.0) / hull.get_width()
            rot = pygame.transform.rotozoom(hull, key_deg, scale_draw)
            self._rot_cache[key_deg] = rot
        img = rot
        if now < self.hit_flash_until:
            img = rot.copy()
            img.fill((95, 45, 55, 0), special_flags=pygame.BLEND_RGB_ADD)
        surface.blit(img, img.get_rect(center=(round(self.x), round(self.y))))

        # 6 бортовых турелей как у фрегата (чуть укрупнённые под масштаб линкора)
        global _TURRET_SCALED_CACHE
        if _TURRET_SCALED_CACHE is None:
            _TURRET_SCALED_CACHE = pygame.transform.smoothscale(
                get_frigate_turret_sprite(), (BOSS_TURRET_SIZE, BOSS_TURRET_SIZE)
            )
        tbase = _TURRET_SCALED_CACHE
        for i in range(6):
            mx, my = self.turret_world(i)
            ta = self.turret_angles[i]
            trot = pygame.transform.rotozoom(tbase, -math.degrees(ta) - 90, 1.0)
            surface.blit(trot, trot.get_rect(center=(round(mx), round(my))))
            if now < self.turret_flash_until[i]:
                gx = mx + math.cos(ta) * 26
                gy = my + math.sin(ta) * 26
                if not blit_anim_frame(surface, "muzzle_enemy", 1, (gx, gy),
                                       rot_deg=-math.degrees(ta) - 90, use_pivot=True, scale=0.9):
                    pygame.draw.circle(surface, (255, 110, 150), (round(gx), round(gy)), 5)

        # Непробиваемое защитное поле (сотовая спрайт-анимация)
        if self.field_active:
            field_alpha = round(120 + 135 * min(1.0, self._deploy_progress))
            blit_anim_frame(surface, "boss_field", now // 62, (self.x, self.y), alpha=field_alpha)
            # Вспышки попаданий заблокированных пуль по контуру поля
            alive_imp = []
            for ix, iy, until in self.field_impacts:
                if now >= until:
                    continue
                alive_imp.append((ix, iy, until))
                fade = (until - now) / 250.0
                rr = max(3, round(6 + (1 - fade) * 16))
                pygame.draw.circle(surface, (215, 155, 255), (round(ix), round(iy)), rr, width=2)
                pygame.draw.circle(surface, (255, 235, 255), (round(ix), round(iy)), max(2, rr // 3))
            self.field_impacts = alive_imp

        # Поле рушится, когда уничтожены оба дронов
        if now < self.field_break_until:
            p = max(0.0, min(1.0, 1.0 - (self.field_break_until - now) / 780.0))
            blit_anim_frame(surface, "shield_break", p * 12, (self.x, self.y), scale=1.65)
        # Если новые дроны только что вылетели и летят на позиции — показываем мягкое формирование поля
        elif self.field_active and self._deploy_progress < 0.85:
            pass

        if include_drones:
            self.draw_drones(surface, now, show_drone_hp=show_drone_hp)

    def draw_drones(self, surface: pygame.Surface, now: int, show_drone_hp: bool = True) -> None:
        # Энергетические связи от живых дронов к защитному полю линкора — наглядно видно, кто держит щит
        if self.field_active:
            for d in self.drones:
                if not (d.alive and d.hp > 0):
                    continue
                dx, dy = self.x - d.x, self.y - d.y
                dist = max(1.0, math.hypot(dx, dy))
                ex = self.x - dx / dist * BOSS_FIELD_RX * 0.86
                ey = self.y - dy / dist * BOSS_FIELD_RY * 0.86
                pygame.draw.line(surface, (110, 50, 175), (round(d.x), round(d.y)), (round(ex), round(ey)), 5)
                pygame.draw.line(surface, (225, 155, 255), (round(d.x), round(d.y)), (round(ex), round(ey)), 2)
        for d in self.drones:
            if show_drone_hp:
                d.draw(surface, now)
            elif d.alive:
                if not blit_anim_frame(surface, "boss_drone_spin", now // 45, (d.x, d.y)):
                    pygame.draw.circle(surface, (195, 95, 255), (round(d.x), round(d.y)), 16)
