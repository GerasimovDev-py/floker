"""Враг «Разбойник» (планета 2): гонится за игроком для тарана и делает рывок под приближающиеся снаряды."""

from __future__ import annotations

import math
import random
from collections import deque

import pygame

from ..constants import (
    ENEMY_BUFF_DROP_CHANCE,
    ENEMY_FIRST_WAVE,
    ENEMY_LIGHT_HP,
    ENEMY_LIGHT_HP_PER_WAVE,
    FPS,
    RAIDER_BULLET_DETECT_RANGE,
    RAIDER_CREDITS,
    RAIDER_DASH_COOLDOWN_S,
    RAIDER_DASH_DURATION_S,
    RAIDER_DASH_SPEED_PX_S,
    RAIDER_HP_FRACTION,
    RAIDER_SPEED_PX_S,
    RAIDER_TURN_SPEED,
    XP_RAIDER_KILL,
)
from ..paths import resource_dir
from ..sprites import make_glow_texture
from ..textures import blit_anim_frame, get_scaled_texture

_RAIDER_BASE: pygame.Surface | None = None
_RAIDER_ROT_CACHE: dict[int, pygame.Surface] = {}
_ENGINE_GLOW: pygame.Surface | None = None
_DASH_GLOW: pygame.Surface | None = None


def _wrap_angle(a: float) -> float:
    return (a + math.pi) % math.tau - math.pi


def _rotate_towards(cur: float, target: float, max_step: float) -> float:
    d = _wrap_angle(target - cur)
    return _wrap_angle(cur + max(-max_step, min(max_step, d)))


def _feather_alpha(surf: pygame.Surface) -> pygame.Surface:
    """Мягко сглаживает альфа-край вырезанного спрайта (лёгкое размытие только канала альфы)."""
    w, h = surf.get_size()
    # Даунскейл 2x и обратно по альфе через smoothscale сглаживает ступеньки бинарной маски
    small = pygame.transform.smoothscale(surf, (max(2, w // 2), max(2, h // 2)))
    back = pygame.transform.smoothscale(small, (w, h))
    # Переносим сглаженный альфа-канал обратно на исходные чёткие RGB (без размытия рисунка)
    alpha_surf = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        for x in range(w):
            a = back.get_at((x, y)).a
            if a > 0:
                r, g, b = surf.get_at((x, y))[:3]
                alpha_surf.set_at((x, y), (r, g, b, a))
    return alpha_surf


def get_raider_base_sprite() -> pygame.Surface:
    """Высокоразрешённый корпус разбойника (высота 180 px, в 2 раза больше экранного) с мягкими альфа-краями."""
    global _RAIDER_BASE
    if _RAIDER_BASE is not None:
        return _RAIDER_BASE
    path = resource_dir() / "example" / "razboinik.png"
    if not path.exists():
        s = pygame.Surface((76, 180), pygame.SRCALPHA)
        pygame.draw.polygon(s, (225, 150, 50), [(38, 4), (68, 64), (72, 172), (4, 172), (8, 64)])
        _RAIDER_BASE = s
        return s

    src = pygame.image.load(str(path)).convert_alpha()
    w, h = src.get_size()

    def sky_like(p) -> bool:
        r, g, b = p[0], p[1], p[2]
        return (b > r + 16 and g > r + 8 and r < 190) or (r > 155 and g > 175 and b > 195 and b - r < 40 and b - r > 12)

    visited = bytearray(w * h)
    q: deque[tuple[int, int]] = deque()

    for x in range(w):
        for y in (0, h - 1):
            idx = y * w + x
            if not visited[idx] and sky_like(src.get_at((x, y))):
                visited[idx] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            idx = y * w + x
            if not visited[idx] and sky_like(src.get_at((x, y))):
                visited[idx] = 1
                q.append((x, y))

    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visited[idx] and sky_like(src.get_at((nx, ny))):
                    visited[idx] = 1
                    q.append((nx, ny))

    out = src.copy()
    out.lock()
    for y in range(h):
        base = y * w
        for x in range(w):
            if visited[base + x]:
                out.set_at((x, y), (0, 0, 0, 0))
    out.unlock()

    # Оставляем только самый большой 8-связный компонент (сам корпус) — удаляет остатки облаков фона
    comp_id = [0] * (w * h)
    comps: list[list[int]] = []
    for y in range(h):
        for x in range(w):
            start = y * w + x
            if out.get_at((x, y)).a < 20 or comp_id[start]:
                continue
            cid = len(comps) + 1
            comp: list[int] = []
            q2: deque[tuple[int, int]] = deque([(x, y)])
            comp_id[start] = cid
            while q2:
                px_, py_ = q2.popleft()
                comp.append(py_ * w + px_)
                for dy_ in (-1, 0, 1):
                    for dx_ in (-1, 0, 1):
                        if dx_ == 0 and dy_ == 0:
                            continue
                        nx, ny = px_ + dx_, py_ + dy_
                        if 0 <= nx < w and 0 <= ny < h:
                            idx = ny * w + nx
                            if comp_id[idx] == 0 and out.get_at((nx, ny)).a >= 20:
                                comp_id[idx] = cid
                                q2.append((nx, ny))
            comps.append(comp)
    if comps:
        keep_set = set(max(comps, key=len))
        for idx in range(w * h):
            if comp_id[idx] and idx not in keep_set:
                out.set_at((idx % w, idx // w), (0, 0, 0, 0))

    bbox = out.get_bounding_rect(min_alpha=12)
    if bbox.width > 4 and bbox.height > 4:
        out = out.subsurface(bbox).copy()

    # Апскейл до высокой базы (180 px) с высококачественным сглаживанием + мягкая альфа-кромка
    th = 180
    tw = max(24, round(th * out.get_width() / max(1, out.get_height())))
    hi = pygame.transform.smoothscale(out, (tw, th))
    _RAIDER_BASE = _feather_alpha(hi)
    return _RAIDER_BASE


_PUFF_CACHE: dict[tuple, pygame.Surface] = {}


def get_raider_sprite() -> pygame.Surface:
    """Совместимость имени — возвращает высокоразрешённую базу корпуса (180 px высотой)."""
    return get_raider_base_sprite()


def _glow_stamp(r: int, col: tuple[int, int, int], additive: bool) -> pygame.Surface:
    """Кэшированный штамп свечения: для аддитивного режима — на чёрном фоне (мягкое радиальное свечение без квадратов),
    для обычного — полупрозрачный кружок на SRCALPHA."""
    bucket = min(8, max(1, r // 2))
    key = (r, col, additive)
    sp = _PUFF_CACHE.get(key)
    if sp is not None:
        return sp
    if additive:
        from ..sprites import make_glow_texture
        sp = pygame.transform.smoothscale(make_glow_texture(max(4, r), col), (max(8, r) * 2, max(8, r) * 2))
    else:
        sp = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(sp, (*col, 110), (sp.get_width() // 2, sp.get_height() // 2), r)
    if len(_PUFF_CACHE) > 180:
        _PUFF_CACHE.clear()
    _PUFF_CACHE[key] = sp
    return sp


class EnemyRaider:
    """Разбойник: не маневрирует в центре, а непрерывно преследует игрока для тарана и дэшится под огонь игрока."""

    is_raider = True
    is_frigate = False
    HITBOX_SIZE = (26, 58)

    def __init__(self, x: float, wave: int = 3, difficulty: str = "normal", rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.wave = wave
        self.difficulty = difficulty
        self.x = float(x)
        self.y = -50.0
        self.vx = 0.0
        self.vy = 380.0
        self.angle = math.pi / 2

        fighter_hp = ENEMY_LIGHT_HP + ENEMY_LIGHT_HP_PER_WAVE * max(0, wave - ENEMY_FIRST_WAVE)
        self.fighter_hp_ref = fighter_hp
        self.max_hp = max(1, int(round(fighter_hp * RAIDER_HP_FRACTION)))
        self.hp = self.max_hp

        self.rect = pygame.Rect(0, 0, *self.HITBOX_SIZE)
        self.rect.center = (round(self.x), round(self.y))

        self.speed_mult = {"easy": 0.88, "normal": 1.0, "hard": 1.15}.get(difficulty, 1.0)
        self.dash_until = 0
        self.next_dash_at = 0
        self.dash_dir_x = 0.0
        self.dash_dir_y = 1.0
        self.dash_count = 0
        self.age_s = 0.0
        self.hit_flash_until = 0
        self.thrust_phase = 0.0
        self.dash_ring_at = 0
        # Пыльно-искровой выхлопной шлейф [x, y, vx, vy, life_s, max_life_s, kind]
        self.exhaust: list[list[float]] = []
        self._exhaust_accum = 0.0
        self.credit_reward = RAIDER_CREDITS
        self.xp_reward = XP_RAIDER_KILL
        self.buff_drop_chance = ENEMY_BUFF_DROP_CHANCE
        self._last_update_ms: int | None = None

    def collides_rect(self, other: pygame.Rect) -> bool:
        dx, dy = other.centerx - self.x, other.centery - self.y
        if abs(dx) > 55.0 or abs(dy) > 55.0:
            return False
        side_x, side_y = -math.sin(self.angle), math.cos(self.angle)
        fwd_x, fwd_y = math.cos(self.angle), math.sin(self.angle)
        lx = dx * side_x + dy * side_y
        ly = -(dx * fwd_x + dy * fwd_y)
        px, py = other.width * 0.45, other.height * 0.45
        return abs(lx) <= 13.0 + px and (-34.0 - py) <= ly <= (30.0 + py)

    def take_damage(self, amount: int, now: int, hit_pos=None) -> bool:
        self.hp -= amount
        self.hit_flash_until = now + 100
        return self.hp <= 0

    def shift_time(self, delta_ms: int) -> None:
        for attr in ("dash_until", "next_dash_at", "hit_flash_until"):
            v = getattr(self, attr)
            if v > 0:
                setattr(self, attr, v + delta_ms)
        if self._last_update_ms is not None:
            self._last_update_ms += delta_ms

    def _incoming_threat(self, bullets: list) -> float | None:
        best_ang = None
        best_score = 0.0
        for b in (bullets or []):
            vx, vy = getattr(b, "vx", 0.0), getattr(b, "vy", 0.0)
            spd = math.hypot(vx, vy)
            if spd < 1.0:
                continue
            rx, ry = self.x - b.x, self.y - b.y
            dist = math.hypot(rx, ry)
            if not (4.0 < dist <= RAIDER_BULLET_DETECT_RANGE):
                continue
            align = (rx * vx + ry * vy) / (dist * spd)
            if align > 0.86:
                score = align / max(30.0, dist)
                if score > best_score:
                    best_score = score
                    best_ang = math.atan2(b.y - self.y, b.x - self.x)
        return best_ang

    def update(
        self,
        now: int,
        player,
        sw: int,
        sh: int,
        asteroids: list,
        other_enemies: list,
        bullets: list | None = None,
    ) -> list:
        if self._last_update_ms is None:
            dt_s = 1.0 / FPS
        else:
            dt_s = min(0.06, max(0.0, (now - self._last_update_ms) / 1000.0))
        self._last_update_ms = now
        self.age_s += dt_s
        self.thrust_phase += dt_s

        px, py = player.rect.center
        to_player_ang = math.atan2(py - self.y, px - self.x)

        if now >= self.next_dash_at and now >= self.dash_until:
            threat_ang = self._incoming_threat(bullets)
            if threat_ang is not None:
                self.dash_count += 1
                self.dash_until = now + round(RAIDER_DASH_DURATION_S * 1000)
                self.next_dash_at = now + round(RAIDER_DASH_COOLDOWN_S * 1000)
                self.dash_ring_at = now
                side_sign = 1.0 if (self.dash_count % 2 == 1) else -1.0
                perp = threat_ang + side_sign * (math.pi * 0.5)
                dx = 0.68 * math.cos(to_player_ang) + 0.55 * math.cos(perp)
                dy = 0.68 * math.sin(to_player_ang) + 0.55 * math.sin(perp)
                ln = math.hypot(dx, dy) or 1.0
                self.dash_dir_x, self.dash_dir_y = dx / ln, dy / ln

        dashing = now < self.dash_until
        if dashing:
            des_vx = self.dash_dir_x * RAIDER_DASH_SPEED_PX_S * self.speed_mult
            des_vy = self.dash_dir_y * RAIDER_DASH_SPEED_PX_S * self.speed_mult
            blend = min(1.0, dt_s * 24.0)
        else:
            lead_t = 0.32
            tx = px + getattr(player, "vx", 0.0) * lead_t
            ty = py + getattr(player, "vy", 0.0) * lead_t
            dx, dy = tx - self.x, ty - self.y
            dist = math.hypot(dx, dy) or 1.0
            spd = RAIDER_SPEED_PX_S * self.speed_mult
            des_vx, des_vy = dx / dist * spd, dy / dist * spd
            for other in other_enemies:
                if other is self or getattr(other, "hp", 0) <= 0 or not getattr(other, "is_raider", False):
                    continue
                ox, oy = self.x - other.x, self.y - other.y
                od = math.hypot(ox, oy)
                if 1.0 < od < 68.0:
                    push = (68.0 - od) * 3.0
                    des_vx += ox / od * push
                    des_vy += oy / od * push
            blend = min(1.0, dt_s * 5.0)

        self.vx += (des_vx - self.vx) * blend
        self.vy += (des_vy - self.vy) * blend
        self.x += self.vx * dt_s
        self.y += self.vy * dt_s

        # Выходной дым и искры из сопла двигателя (мировые координаты — остаются позади летящего корпуса)
        noz_x = self.x - math.cos(self.angle) * 44
        noz_y = self.y - math.sin(self.angle) * 44
        bx = -math.cos(self.angle)
        by = -math.sin(self.angle)
        self._exhaust_accum += dt_s * (90.0 if dashing else 36.0)
        while self._exhaust_accum >= 1.0:
            self._exhaust_accum -= 1.0
            spread = self.rng.uniform(-0.45, 0.45)
            cs, sn = math.cos(spread), math.sin(spread)
            ddx = bx * cs - by * sn
            ddy = bx * sn + by * cs
            espd = self.rng.uniform(60.0, 130.0) * (1.7 if dashing else 1.0)
            life = self.rng.uniform(0.20, 0.42) * (0.75 if dashing else 1.0)
            kind = 1 if self.rng.random() < (0.55 if dashing else 0.30) else 0  # 1 — искра, 0 — дым
            self.exhaust.append([noz_x, noz_y, ddx * espd, ddy * espd, life, life, kind])
        alive_ex = []
        for p in self.exhaust:
            p[4] -= dt_s
            if p[4] > 0:
                p[0] += p[2] * dt_s
                p[1] += p[3] * dt_s
                p[2] *= 0.96
                p[3] *= 0.96
                alive_ex.append(p)
        self.exhaust = alive_ex[-90:]

        if self.x < 22.0:
            self.x, self.vx = 22.0, abs(self.vx)
        elif self.x > sw - 22.0:
            self.x, self.vx = sw - 22.0, -abs(self.vx)
        if self.y < -38.0:
            self.y, self.vy = -38.0, abs(self.vy) * 0.5
        elif self.y > sh - 96.0:
            self.y, self.vy = sh - 96.0, -abs(self.vy) * 0.5

        aim = to_player_ang if abs(_wrap_angle(to_player_ang - self.angle)) < 2.4 else math.atan2(self.vy, self.vx)
        self.angle = _rotate_towards(self.angle, aim, RAIDER_TURN_SPEED * (2.0 if dashing else 1.0) * dt_s)
        self.rect.center = (round(self.x), round(self.y))
        return []

    def _draw_engine_plume(self, surface: pygame.Surface, noz_x: float, noz_y: float, dashing: bool, now: int) -> None:
        """Многослойный детальный форсаж: ореол, анимация спрайт-листа, ударные ромбы и белое ядро."""
        global _ENGINE_GLOW, _DASH_GLOW
        if _ENGINE_GLOW is None:
            _ENGINE_GLOW = make_glow_texture(32, (255, 120, 30))
        if _DASH_GLOW is None:
            _DASH_GLOW = make_glow_texture(32, (60, 200, 255))

        fwd_x, fwd_y = math.cos(self.angle), math.sin(self.angle)
        side_x, side_y = -fwd_y, fwd_x
        deg = -math.degrees(self.angle) - 90
        flick = 0.90 + 0.16 * math.sin(now * 0.075) + 0.08 * math.sin(now * 0.173)

        # Слои рисуются на отдельной поверхности и накладываются аддитивно — без закрашивания фактуры пламени
        plume_len = (56.0 if dashing else 28.0) * flick
        w0 = 10.0 if dashing else 7.0
        cx0, cy0 = noz_x, noz_y

        def ring_at(dist: float, hw: float):
            bx, by = cx0 + fwd_x * dist, cy0 + fwd_y * dist
            return ((bx + side_x * hw, by + side_y * hw), (bx - side_x * hw, by - side_y * hw))

        # Мягкий аддитивный ореол двигателя
        glow_s = _DASH_GLOW if dashing else _ENGINE_GLOW
        gr = round((70 if dashing else 46) * flick)
        glow_big = pygame.transform.smoothscale(glow_s, (gr * 2, gr * 2))
        surface.blit(glow_big, glow_big.get_rect(center=(round(noz_x + fwd_x * 8), round(noz_y + fwd_y * 8))),
                     special_flags=pygame.BLEND_RGB_ADD)

        # Мягкая аддитивная внешняя аура струи под спрайт-листом
        aura = pygame.Surface((140, 140), pygame.SRCALPHA)
        ax0, ay0 = 70.0, 70.0
        a_tip = (ax0 - fwd_x * plume_len * 0.85, ay0 - fwd_y * plume_len * 0.85)
        a_l, a_r = (ax0 - side_x * w0, ay0 - side_y * w0), (ax0 + side_x * w0, ay0 + side_y * w0)
        pygame.draw.polygon(aura, (120, 45, 12, 90) if not dashing else (30, 120, 255, 110),
                            [(round(a_l[0]), round(a_l[1])), (round(a_tip[0]), round(a_tip[1])), (round(a_r[0]), round(a_r[1]))])
        surface.blit(aura, (round(cx0 - 70), round(cy0 - 70)), special_flags=pygame.BLEND_RGB_ADD)

        # Покадровое детализированное пламя из спрайт-листа движка поверх ореола
        anim_scale = (1.45 if dashing else 1.15) * flick
        blit_anim_frame(surface, "enemy_thruster", self.thrust_phase * 40.0, (noz_x, noz_y),
                        rot_deg=deg, use_pivot=True, scale=anim_scale)

        # Ударные (маховские) ромбы внутри струи поверх пламени — реалистичный форсаж
        for k in range(4 if dashing else 2):
            dd = 6.0 + k * (9.5 if dashing else 7.0)
            if dd > plume_len * 0.75:
                break
            dx_p = noz_x + fwd_x * dd
            dy_p = noz_y + fwd_y * dd
            r1 = (3.0 - k * 0.4) if dashing else (2.3 - k * 0.35)
            rad = max(1.5, r1)
            diamond = [
                (round(dx_p + fwd_x * rad * 1.5), round(dy_p + fwd_y * rad * 1.5)),
                (round(dx_p + side_x * rad * 0.8), round(dy_p + side_y * rad * 0.8)),
                (round(dx_p - fwd_x * rad * 1.5), round(dy_p - fwd_y * rad * 1.5)),
                (round(dx_p - side_x * rad * 0.8), round(dy_p - side_y * rad * 0.8)),
            ]
            pygame.draw.polygon(surface, (255, 252, 225) if not dashing else (240, 255, 255), diamond)

    def draw(self, surface: pygame.Surface, now: int | None = None) -> None:
        now = pygame.time.get_ticks() if now is None else now
        dashing = now < self.dash_until
        cx, cy = self.x, self.y

        # Мягкий дымный шлейф (под пламенем, кэшированные мягкие пятна — без выделений памяти каждый кадр)
        for p in self.exhaust:
            if p[6] == 1:
                continue
            ratio = max(0.0, min(1.0, p[4] / max(0.01, p[5])))
            rr = max(2, round(8.0 * (1.2 - 0.5 * ratio)))
            sp = _glow_stamp(rr, (78, 58, 44) if not dashing else (28, 78, 135), additive=True)
            surface.blit(sp, sp.get_rect(center=(round(p[0]), round(p[1]))), special_flags=pygame.BLEND_RGB_ADD)

        # Ударные волны-кольца при рывке (расходятся от сопла и затухают)
        if self.dash_ring_at > 0:
            elapsed = (now - self.dash_ring_at) / 1000.0
            if 0.0 <= elapsed < 0.45:
                for k, delay in enumerate((0.0, 0.09)):
                    t = (elapsed - delay) / 0.36
                    if 0.0 <= t < 1.0:
                        noz_x = cx - math.cos(self.angle) * (26 + t * 36)
                        noz_y = cy - math.sin(self.angle) * (26 + t * 36)
                        rr = round(10 + t * 30)
                        alpha = round(220 * (1.0 - t))
                        ring_s = pygame.Surface((rr * 2 + 6, rr * 2 + 6), pygame.SRCALPHA)
                        pygame.draw.circle(ring_s, (120, 230, 255, alpha), (ring_s.get_width() // 2, ring_s.get_height() // 2), rr, width=2)
                        surface.blit(ring_s, ring_s.get_rect(center=(round(noz_x), round(noz_y))))

        noz_x = cx - math.cos(self.angle) * 32
        noz_y = cy - math.sin(self.angle) * 32
        self._draw_engine_plume(surface, noz_x, noz_y, dashing, now)

        # Горячие искры летят сквозь пламя и остаются позади — рисуются поверх факела
        for p in self.exhaust:
            if p[6] != 1:
                continue
            ratio = max(0.0, min(1.0, p[4] / max(0.01, p[5])))
            px_, py_ = round(p[0]), round(p[1])
            rr = max(4, round(9 * ratio))
            sp = _glow_stamp(rr, (255, 145, 45) if not dashing else (60, 195, 255), additive=True)
            surface.blit(sp, sp.get_rect(center=(px_, py_)), special_flags=pygame.BLEND_RGB_ADD)
            core_col = (255, round(190 + 50 * ratio), 110) if not dashing else (215, 250, 255)
            pygame.draw.circle(surface, core_col, (px_, py_), max(1, round(2 * ratio)))

        # Суперсемплингованный корпус из высокой базы (180 px -> 90 px через rotozoom с фильтрацией), шаг 0.5°
        deg = -math.degrees(self.angle) - 90
        key_half = int(round(deg * 2)) % 720
        rot = _RAIDER_ROT_CACHE.get(key_half)
        if rot is None:
            rot = pygame.transform.rotozoom(get_raider_base_sprite(), key_half * 0.5, 0.5)
            if len(_RAIDER_ROT_CACHE) > 720:
                _RAIDER_ROT_CACHE.clear()
            _RAIDER_ROT_CACHE[key_half] = rot
        img = rot
        if now < self.hit_flash_until:
            img = rot.copy()
            img.fill((110, 55, 45, 0), special_flags=pygame.BLEND_RGB_ADD)
        surface.blit(img, img.get_rect(center=(round(cx), round(cy))))

        # Бортовые навигационные огни на законцовках крыльев (мигают мягко — деталь корпуса)
        fwd_x, fwd_y = math.cos(self.angle), math.sin(self.angle)
        side_x, side_y = -fwd_y, fwd_x
        blink = 0.55 + 0.45 * math.sin(now * 0.009)
        for sgn, col in ((1.0, (80, 255, 140)), (-1.0, (255, 80, 80))):
            lx = cx + side_x * sgn * 20 - fwd_x * 14
            ly = cy + side_y * sgn * 20 - fwd_y * 14
            pygame.draw.circle(surface, (round(col[0] * blink), round(col[1] * blink), round(col[2] * blink)),
                               (round(lx), round(ly)), 2)

        # Красные угловые скобы при рывке
        if dashing:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    bx, by = cx + sx * 26, cy + sy * 34
                    pygame.draw.line(surface, (255, 75, 85), (round(bx - sx * 7), round(by)), (round(bx), round(by)), 2)
                    pygame.draw.line(surface, (255, 75, 85), (round(bx), round(by - sy * 7)), (round(bx), round(by)), 2)

        if 0 < self.hp < self.max_hp:
            bar = pygame.Rect(round(cx - 18), round(cy - 46), 36, 4)
            pygame.draw.rect(surface, (20, 12, 18), bar, border_radius=2)
            fw = round(bar.width * max(0.0, self.hp / max(1, self.max_hp)))
            if fw:
                pygame.draw.rect(surface, (255, 110, 60), (bar.x, bar.y, fw, bar.height), border_radius=2)
