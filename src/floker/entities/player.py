"""Корабль игрока: инерционная физика, крен на виражах, манёвровые сопла и рывок (дэш) на Shift."""

from __future__ import annotations

import math
import random

import pygame

from ..constants import (
    DASH_COOLDOWN_MS,
    DASH_DIRECTION_MODE,
    DASH_DURATION_MS,
    DASH_INVULN_MS,
    DASH_SPEED_PX_S,
    FPS,
    HEIGHT,
    PLAYER_ACCEL_RESPONSE,
    PLAYER_BRAKE_RESPONSE,
    PLAYER_HEIGHT,
    PLAYER_INVULN_MS,
    PLAYER_MAX_HP,
    PLAYER_SPEED,
    PLAYER_WIDTH,
    WIDTH,
)
from ..sprites import get_engine_glow, get_player_ship_hd_sprite, get_ship_dash_ghost_sprite, get_ship_sprite
from ..textures import blit_anim_frame, get_scaled_texture, get_texture


def _key_down(keys, key_const: int) -> bool:
    if keys is None:
        return False
    try:
        return bool(keys[key_const])
    except (IndexError, KeyError, TypeError):
        return False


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
        self.max_hp = PLAYER_MAX_HP
        self.hp = self.max_hp
        self.speed = PLAYER_SPEED  # максимальная скорость в px/кадр при базовом FPS
        self.angle = -math.pi / 2
        self.invuln_until = 0
        # Скорость в px/с: при разгоне плавно растёт, при отпускании клавиш плавно гаснет
        self.vx = 0.0
        self.vy = 0.0
        self._fx = float(self.rect.x)
        self._fy = float(self.rect.y)
        self._last_rect_pos = (self.rect.x, self.rect.y)
        self._cached_deg: float | None = None
        self._rotated_sprite: pygame.Surface | None = None

        # Дэш (рывок) по Shift
        self.dash_dir_x = 0.0
        self.dash_dir_y = -1.0
        self.dash_until = 0
        self.dash_cooldown_until = 0
        self.dash_invuln_until = 0
        self.dash_ready_pulse_until = 0
        # Постоянные модификаторы корабля от Космической станции (применяются при старте забега)
        self.station_speed_mult = 1.0
        self.station_bullet_speed_mult = 1.0
        self.dash_cooldown_mult = 1.0
        self.dash_range_mult = 1.0
        self._prev_move_ms: float | None = None
        self._ghost_accum_s = 0.0
        self.ghosts: list[list[float]] = []  # [cx, cy, hull_deg, life_s, max_life_s]
        self._ghost_rot_cache: dict[int, pygame.Surface] = {}

        # Инерционные эффекты и манёвровые двигатели
        self.bank_offset_deg = 0.0     # визуальный крен корпуса на боковом разгоне/вираже
        self._fwd_acc_sm = 0.0         # сглаженное продольное ускорение (px/с²)
        self._lat_acc_sm = 0.0         # сглаженное боковое ускорение (px/с²)
        self._dash_settle_until = 0    # короткое окно мягкого гашения сверхскорости после выхода из рывка
        self._was_dashing_prev = False
        self._trail_l: list[list[float]] = []  # [x, y, life_s]
        self._trail_r: list[list[float]] = []
        self._trail_accum_s = 0.0

    # ---------- Состояние неуязвимости и таймеры ----------

    def is_invulnerable(self, now: int) -> bool:
        return now < self.invuln_until or now < self.dash_invuln_until

    def shift_time(self, delta_ms: int) -> None:
        """Сдвигает таймеры при снятии с паузы, чтобы рывок и неуязвимость не сгорали в меню."""
        for attr in ("invuln_until", "dash_until", "dash_cooldown_until", "dash_invuln_until", "_dash_settle_until"):
            val = getattr(self, attr)
            if val > 0:
                setattr(self, attr, val + delta_ms)
        if self._prev_move_ms is not None:
            self._prev_move_ms += delta_ms

    def take_damage(self, amount: int, now: int) -> bool:
        """Наносит урон, если корабль не в неуязвимости. Возвращает True при попадании."""
        if self.is_invulnerable(now):
            return False
        self.hp = max(0, self.hp - amount)
        self.invuln_until = now + PLAYER_INVULN_MS
        return True

    @property
    def is_dead(self) -> bool:
        return self.hp <= 0

    def velocity_per_frame(self) -> tuple[float, float]:
        """Мгновенная скорость в px/кадр (для расчёта упреждения стрельбы врагов)."""
        return (self.vx / FPS, self.vy / FPS)

    # ---------- Дэш (рывок) ----------

    def dash_cooldown_ms(self) -> int:
        """Фактическое время перезарядки рывка с учётом постоянных улучшений станции."""
        return max(200, round(DASH_COOLDOWN_MS * max(0.35, self.dash_cooldown_mult)))

    def dash_cooldown_ratio(self, now: int) -> float:
        """Доля перезарядки от 0 (готов) до 1 (только что запущен)."""
        if now >= self.dash_cooldown_until:
            return 0.0
        return max(0.0, min(1.0, (self.dash_cooldown_until - now) / self.dash_cooldown_ms()))

    def compute_dash_direction(
        self,
        target: tuple[int, int],
        keys=None,
        sw: int | None = None,
        sh: int | None = None,
        mode: str | None = None,
        keybinds=None,
    ) -> tuple[float, float]:
        """Выбирает вектор рывка по настройке `DASH_DIRECTION_MODE`."""
        mode = mode or DASH_DIRECTION_MODE
        if keys is None and mode == "smart":
            try:
                keys = pygame.key.get_pressed()
            except pygame.error:
                keys = None

        if keybinds is not None:
            kx = float(keybinds.is_pressed("move_right", keys)) - float(keybinds.is_pressed("move_left", keys))
            ky = float(keybinds.is_pressed("move_down", keys)) - float(keybinds.is_pressed("move_up", keys))
        else:
            kx = float(_key_down(keys, pygame.K_d) or _key_down(keys, pygame.K_RIGHT)) - float(
                _key_down(keys, pygame.K_a) or _key_down(keys, pygame.K_LEFT)
            )
            ky = float(_key_down(keys, pygame.K_s) or _key_down(keys, pygame.K_DOWN)) - float(
                _key_down(keys, pygame.K_w) or _key_down(keys, pygame.K_UP)
            )
        cx, cy = self.rect.center

        def norm(vx: float, vy: float) -> tuple[float, float] | None:
            length = math.hypot(vx, vy)
            return (vx / length, vy / length) if length > 1e-6 else None

        if mode == "aim":
            chosen = norm(target[0] - cx, target[1] - cy)
        elif mode == "away_cursor":
            chosen = norm(cx - target[0], cy - target[1])
        elif mode == "center":
            tx = (sw / 2.0) if sw is not None else cx
            ty = (sh / 2.0) if sh is not None else cy
            chosen = norm(tx - cx, ty - cy)
            if chosen is None:
                chosen = (kx, ky) if (kx or ky) else None
        else:  # "smart": по клавишам движения, а если они не нажаты — к курсору
            chosen = norm(kx, ky) if (kx or ky) else norm(target[0] - cx, target[1] - cy)

        return chosen if chosen is not None else (0.0, -1.0)

    def try_dash(
        self,
        now: int,
        target: tuple[int, int],
        keys=None,
        sw: int | None = None,
        sh: int | None = None,
        mode: str | None = None,
        keybinds=None,
    ) -> bool:
        """Запускает рывок, если перезарядка прошла. Возвращает True при успешном старте."""
        if self.is_dead or now < self.dash_cooldown_until:
            return False
        dx, dy = self.compute_dash_direction(target, keys=keys, sw=sw, sh=sh, mode=mode, keybinds=keybinds)
        self.dash_dir_x, self.dash_dir_y = dx, dy
        self.dash_until = now + DASH_DURATION_MS
        self.dash_cooldown_until = now + self.dash_cooldown_ms()
        self.dash_invuln_until = now + DASH_INVULN_MS
        self._ghost_accum_s = 0.0
        deg = -math.degrees(self.angle) - 90
        self.ghosts.append([float(self.rect.centerx), float(self.rect.centery), deg, 0.30, 0.30])
        return True

    # ---------- Движение и инерция ----------

    def move(self, keys, dt_s: float = 1.0 / FPS, now_ms: float | None = None, keybinds=None) -> None:
        now = pygame.time.get_ticks() if now_ms is None else now_ms

        # Если координаты rect были изменены извне (телепорт/тест/смена разрешения) — синхронизируемся
        if (self.rect.x, self.rect.y) != self._last_rect_pos:
            self._fx = float(self.rect.x)
            self._fy = float(self.rect.y)

        # Подсветка момента, когда рывок снова зарядился
        if (
            self._prev_move_ms is not None
            and self.dash_cooldown_until > 0
            and self._prev_move_ms < self.dash_cooldown_until <= now
        ):
            self.dash_ready_pulse_until = int(now) + 260
        self._prev_move_ms = now

        if keybinds is not None:
            dx = float(keybinds.is_pressed("move_right", keys)) - float(keybinds.is_pressed("move_left", keys))
            dy = float(keybinds.is_pressed("move_down", keys)) - float(keybinds.is_pressed("move_up", keys))
        else:
            dx = float(_key_down(keys, pygame.K_d) or _key_down(keys, pygame.K_RIGHT)) - float(
                _key_down(keys, pygame.K_a) or _key_down(keys, pygame.K_LEFT)
            )
            dy = float(_key_down(keys, pygame.K_s) or _key_down(keys, pygame.K_DOWN)) - float(
                _key_down(keys, pygame.K_w) or _key_down(keys, pygame.K_UP)
            )
        target_vx = target_vy = 0.0
        if dx or dy:
            length = math.hypot(dx, dy)
            top_speed_px_s = self.speed * FPS
            target_vx = dx / length * top_speed_px_s
            target_vy = dy / length * top_speed_px_s

        prev_vx, prev_vy = self.vx, self.vy
        is_dashing = now < self.dash_until
        if self._was_dashing_prev and not is_dashing:
            # Сразу после рывка мягко гасим лишнюю скорость скачка, чтобы он не уносил корабль слишком далеко
            self._dash_settle_until = now + 170
        self._was_dashing_prev = is_dashing

        if is_dashing:
            # Кривая тяги рывка: резкий старт и плавное замедление скачка
            u = max(0.0, min(1.0, 1.0 - (self.dash_until - now) / DASH_DURATION_MS))
            dash_speed = DASH_SPEED_PX_S * self.dash_range_mult * (1.0 - 0.7 * u)
            step_vx = self.dash_dir_x * dash_speed
            step_vy = self.dash_dir_y * dash_speed
            # Скоростной вектор тоже тянется за рывком — на выходе корабль продолжает скользить
            v_blend = min(1.0, dt_s * 24.0)
            self.vx += (step_vx - self.vx) * v_blend
            self.vy += (step_vy - self.vy) * v_blend
        else:
            response = PLAYER_ACCEL_RESPONSE if (dx or dy) else PLAYER_BRAKE_RESPONSE
            if now < self._dash_settle_until:
                response = max(response, 6.5)
            blend = 1.0 - math.exp(-response * dt_s)
            self.vx += (target_vx - self.vx) * blend
            self.vy += (target_vy - self.vy) * blend
            step_vx, step_vy = self.vx, self.vy

        self._fx += step_vx * dt_s
        self._fy += step_vy * dt_s
        self.rect.x = round(self._fx)
        self.rect.y = round(self._fy)

        disp = pygame.display.get_surface()
        w, h = disp.get_size() if disp else (WIDTH, HEIGHT)
        before = (self.rect.x, self.rect.y)
        self.rect.clamp_ip(pygame.Rect(0, 0, w, h))
        if (self.rect.x, self.rect.y) != before:
            if self.rect.x != before[0]:
                self.vx = 0.0 if not is_dashing else self.vx * 0.4
                self._fx = float(self.rect.x)
            if self.rect.y != before[1]:
                self.vy = 0.0 if not is_dashing else self.vy * 0.4
                self._fy = float(self.rect.y)
        self._last_rect_pos = (self.rect.x, self.rect.y)

        # --- Сглаженные ускорения и крен корпуса (эффекты откликаются на физику, а не только клавиши) ---
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))
        safe_dt = max(1e-4, dt_s)
        ax = (self.vx - prev_vx) / safe_dt
        ay = (self.vy - prev_vy) / safe_dt
        fwd_acc = ax * fwd[0] + ay * fwd[1]
        lat_acc = ax * side[0] + ay * side[1]
        acc_blend = min(1.0, safe_dt * 11.0)
        self._fwd_acc_sm += (fwd_acc - self._fwd_acc_sm) * acc_blend
        self._lat_acc_sm += (lat_acc - self._lat_acc_sm) * acc_blend

        vel_lat = self.vx * side[0] + self.vy * side[1]
        target_bank = max(-9.0, min(9.0, vel_lat * 0.022))
        self.bank_offset_deg += (target_bank - self.bank_offset_deg) * min(1.0, safe_dt * 8.0)

        cx, cy = self.rect.center
        hull_deg = -math.degrees(self.angle) - 90 - self.bank_offset_deg

        # Призраки рывка
        self._ghost_accum_s += safe_dt
        if is_dashing:
            while self._ghost_accum_s >= 0.018:
                self._ghost_accum_s -= 0.018
                self.ghosts.append([float(cx), float(cy), hull_deg, 0.28, 0.28])
        else:
            self._ghost_accum_s = 0.0
        self.ghosts = [[x, y, d, life - safe_dt, ml] for x, y, d, life, ml in self.ghosts if life - safe_dt > 0.0]
        if len(self.ghosts) > 22:
            self.ghosts = self.ghosts[-22:]

        # Тонкий вихревой след с законцовок крыльев на скорости (в дополнение к выхлопу)
        speed_ratio = math.hypot(self.vx, self.vy) / max(1.0, self.speed * FPS)
        self._trail_l = [[x, y, t - safe_dt] for x, y, t in self._trail_l if t - safe_dt > 0]
        self._trail_r = [[x, y, t - safe_dt] for x, y, t in self._trail_r if t - safe_dt > 0]
        self._trail_accum_s += safe_dt
        if (speed_ratio > 0.32 or is_dashing) and self._trail_accum_s >= 0.016:
            self._trail_accum_s = 0.0
            for sign_s, lst in ((-1.0, self._trail_l), (1.0, self._trail_r)):
                lx_local = sign_s * 28.0
                wx_off = side[0] * lx_local - fwd[0] * 18.0
                wy_off = side[1] * lx_local - fwd[1] * 18.0
                lst.append([float(cx + wx_off), float(cy + wy_off), 0.34 if not is_dashing else 0.40])
            if len(self._trail_l) > 26:
                self._trail_l = self._trail_l[-26:]
                self._trail_r = self._trail_r[-26:]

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

    # ---------- Отрисовка ----------

    def _blit_ghosts(self, surface: pygame.Surface) -> None:
        if not self.ghosts:
            return
        base = get_ship_dash_ghost_sprite()
        for gx, gy, gdeg, life, max_life in self.ghosts:
            key = round(gdeg / 3.0) * 3
            rot = self._ghost_rot_cache.get(key)
            if rot is None:
                rot = pygame.transform.rotozoom(base, key, 1.0)
                if len(self._ghost_rot_cache) > 180:
                    self._ghost_rot_cache.clear()
                self._ghost_rot_cache[key] = rot
            img = rot.copy()
            img.set_alpha(round(135 * (life / max_life)))
            surface.blit(img, img.get_rect(center=(round(gx), round(gy))))

    def _draw_wing_trails(self, surface: pygame.Surface) -> None:
        for trail in (self._trail_l, self._trail_r):
            for i in range(1, len(trail)):
                x0, y0, life0 = trail[i - 1]
                x1, y1, life1 = trail[i]
                fade = max(0.0, min(1.0, (life0 + life1) * 0.5 / 0.34))
                col_outer = (round(35 * fade), round(85 * fade), round(130 * fade))
                col_core = (round(95 * fade), round(185 * fade), round(240 * fade))
                pygame.draw.line(surface, col_outer, (round(x0), round(y0)), (round(x1), round(y1)), 3)
                pygame.draw.line(surface, col_core, (round(x0), round(y0)), (round(x1), round(y1)), 1)

    def draw(self, surface: pygame.Surface, now: int | None = None) -> None:
        now = pygame.time.get_ticks() if now is None else now
        cx, cy = self.rect.center

        # Мерцание только при неуязвимости от урона; во время рывка рисуются призраки и поток скорости
        in_invuln = now < self.invuln_until
        if in_invuln and (now // 70) % 2 == 0:
            alpha_mult = 0.55
        else:
            alpha_mult = 1.0

        is_dashing = now < self.dash_until
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))

        self._draw_wing_trails(surface)
        self._blit_ghosts(surface)

        # Поток линий скорости вокруг корабля во время скачка
        if is_dashing:
            u = max(0.0, min(1.0, 1.0 - (self.dash_until - now) / DASH_DURATION_MS))
            fade = (1.0 - u) ** 1.3
            dx, dy = self.dash_dir_x, self.dash_dir_y
            px, py = -dy, dx  # перпендикуляр к вектору рывка
            for k, off in enumerate((-30.0, -20.0, -11.0, -4.0, 4.0, 11.0, 20.0, 30.0)):
                back_off = 22.0 + (k % 3) * 11.0 + u * 26.0
                length = (44.0 + (k % 4) * 12.0) * (0.45 + 0.55 * fade)
                sx0 = cx + px * off - dx * back_off
                sy0 = cy + py * off - dy * back_off
                sx1 = sx0 - dx * length
                sy1 = sy0 - dy * length
                col = (round(110 * fade), round(210 * fade), round(255 * fade))
                pygame.draw.line(surface, col, (round(sx0), round(sy0)), (round(sx1), round(sy1)), 2 if k % 2 == 0 else 1)

        # Основное пламя двигателей: реагирует на тягу, скорость и рывок
        speed_ratio = math.hypot(self.vx, self.vy) / max(1.0, self.speed * FPS)
        thrust_mag = min(1.35, speed_ratio + 0.2)
        flame_scale = (0.82 + 0.2 * thrust_mag) * (1.5 if is_dashing else 1.0)
        deg_visual = -math.degrees(self.angle) - 90 - self.bank_offset_deg
        for offset in (-6.5, 6.5):
            ex = cx - fwd[0] * 20 + side[0] * offset
            ey = cy - fwd[1] * 20 + side[1] * offset
            frame_idx = now // (24 if is_dashing else 38) + (0 if offset < 0 else 3)
            drawn = blit_anim_frame(
                surface, "player_thruster", frame_idx, (ex, ey),
                rot_deg=deg_visual, use_pivot=True, scale=flame_scale,
            )
            if not drawn:
                glow = get_engine_glow()
                flame_len = int((13 + 12 * thrust_mag) * random.uniform(0.85, 1.15)) * (2 if is_dashing else 1)
                tip = (ex - fwd[0] * flame_len, ey - fwd[1] * flame_len)
                plume = [(ex + side[0] * 3.2, ey + side[1] * 3.2), tip, (ex - side[0] * 3.2, ey - side[1] * 3.2)]
                pygame.draw.polygon(surface, (255, 115, 30), plume)
                surface.blit(glow, glow.get_rect(center=(round(ex), round(ey))), special_flags=pygame.BLEND_RGB_ADD)

        # Дополнительный свет форсажа при высокой скорости/рывке
        if speed_ratio > 0.45 or is_dashing:
            boost_k = min(1.6, speed_ratio * 0.5 + (0.8 if is_dashing else 0.0))
            gs = round(30 + 22 * boost_k)
            glow_tex = get_scaled_texture("glows/engine_glow.png", gs, gs, alpha=False)
            if glow_tex is not None:
                alpha_surf = glow_tex
                for offset in (-6.5, 6.5):
                    ex = cx - fwd[0] * 23 + side[0] * offset
                    ey = cy - fwd[1] * 23 + side[1] * offset
                    surface.blit(alpha_surf, alpha_surf.get_rect(center=(round(ex), round(ey))), special_flags=pygame.BLEND_RGB_ADD)

        # Ретро-двигатели у носа при активном торможении (не при пассивном инерционном скольжении)
        if not is_dashing and self._fwd_acc_sm < -1450.0:
            retro_k = min(1.2, -self._fwd_acc_sm / 3600.0)
            retro_deg = math.degrees(math.atan2(fwd[0], fwd[1]))
            for off in (-6.5, 6.5):
                rx = cx + fwd[0] * 27.0 + side[0] * off
                ry = cy + fwd[1] * 27.0 + side[1] * off
                if not blit_anim_frame(surface, "player_thruster", now // 30, (rx, ry),
                                       rot_deg=retro_deg, use_pivot=True, scale=0.45 + 0.3 * retro_k):
                    tip = (rx + fwd[0] * 14 * retro_k, ry + fwd[1] * 14 * retro_k)
                    pygame.draw.circle(surface, (255, 170, 60), (round(tip[0]), round(tip[1])), 3)

        # Холодные манёвровые сопла на боках при боковом ускорении (A/D или уклонение)
        if not is_dashing and abs(self._lat_acc_sm) > 850.0:
            # Боковое ускорение вдоль +side требует выброса газа с противоположного борта
            gas_side = -1.0 if self._lat_acc_sm > 0 else 1.0
            puff_scale = 0.75 + min(0.9, abs(self._lat_acc_sm) / 3800.0)
            for idx_l, ly_local in enumerate((4.0, 18.0)):
                bx = cx - fwd[0] * ly_local + side[0] * (gas_side * 27.0)
                by = cy - fwd[1] * ly_local + side[1] * (gas_side * 27.0)
                blit_anim_frame(surface, "maneuver_puff", int(now // 30) + idx_l * 2, (bx, by), scale=puff_scale)

        # Корпус с учётом банкового крена на манёвре (поворот напрямую из HD-спрайта 320×320 — без двойного мыла)
        deg_hull = deg_visual
        if self._rotated_sprite is None or self._cached_deg is None or abs(deg_hull - self._cached_deg) > 0.6:
            hd_ship = get_player_ship_hd_sprite()
            self._rotated_sprite = pygame.transform.rotozoom(hd_ship, deg_hull, 80.0 / hd_ship.get_width())
            self._cached_deg = deg_hull
        img = self._rotated_sprite
        if alpha_mult < 1.0:
            img = img.copy()
            img.set_alpha(round(255 * alpha_mult))
        surface.blit(img, img.get_rect(center=(cx, cy)))

        # Дуга перезарядки рывка вокруг корпуса (ненавязчивая и всегда видна при погоне за волной)
        if not self.is_dead and 0 < self.dash_cooldown_ratio(now) < 1.0 and not is_dashing:
            ratio = 1.0 - self.dash_cooldown_ratio(now)
            r = 35
            rect = pygame.Rect(cx - r, cy - r, r * 2, r * 2)
            pygame.draw.circle(surface, (24, 42, 62), (cx, cy), r, width=1)
            if ratio > 0.02:
                pygame.draw.arc(surface, (85, 205, 255), rect, math.pi / 2 - math.tau * ratio, math.pi / 2, 2)

        # Короткая вспышка-кольцо в момент готовности рывка
        if now < self.dash_ready_pulse_until and not self.is_dead:
            p = (self.dash_ready_pulse_until - now) / 260.0
            rr = round(34 + (1.0 - p) * 14)
            col = (round(40 + 85 * p), round(90 + 130 * p), round(120 + 135 * p))
            pygame.draw.circle(surface, col, (cx, cy), rr, width=2)

        if in_invuln:
            if not blit_anim_frame(surface, "player_shield", now // 80, (cx, cy)):
                shield_r = 32 + round(2 * math.sin(now * 0.02))
                pygame.draw.circle(surface, (90, 215, 255), (cx, cy), shield_r, width=2)
                pygame.draw.circle(surface, (45, 110, 180), (cx, cy), shield_r - 4, width=1)
