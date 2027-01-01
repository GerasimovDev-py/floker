"""Тяжёлые зенитные турели базы с плавным наведением на ближайший астероид."""

import math
import random

import pygame

from ..constants import (
    TURRET_AIM_TOLERANCE,
    TURRET_DAMAGE,
    TURRET_FIRE_INTERVAL_MS,
    TURRET_RANGE_SCREEN_FRACTION,
    TURRET_MIN_RANGE,
    TURRET_SHIP_DAMAGE,
    TURRET_SHIP_HIT_CHANCE,
    TURRET_SHIP_INTERVAL_MS,
    TURRET_SHIP_LOCK_MS,
    TURRET_SHIP_TURN_SPEED,
    TURRET_TURN_SPEED,
)
from ..sprites import make_glow_texture
from ..textures import blit_anim_frame, get_animation, get_texture
from .asteroid import Asteroid

_PIVOT_Y_OFFSET = 22  # центр вращения ствольной коробки над верхом базы
_BARREL_LENGTH = 47
_SPRITE_SIZE = 112
_ASSEMBLY_CACHE: dict[int, pygame.Surface] = {}
_MUZZLE_GLOW: pygame.Surface | None = None


def _wrap_angle(angle: float) -> float:
    return (angle + math.pi) % math.tau - math.pi


def _rotate_towards(current: float, target: float, max_step: float) -> float:
    diff = _wrap_angle(target - current)
    step = max(-max_step, min(max_step, diff))
    return _wrap_angle(current + step)


def _build_assembly(recoil_step: int) -> pygame.Surface:
    """Детализированная поворотная часть турели (стволы смотрят вверх, ось вращения — центр)."""
    ss = 3
    size = _SPRITE_SIZE * ss
    c = _SPRITE_SIZE * ss // 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)

    def box(x: float, y: float, w: float, h: float) -> pygame.Rect:
        return pygame.Rect(round(c + x * ss), round(c + y * ss), round(w * ss), round(h * ss))

    def poly(points) -> list[tuple[int, int]]:
        return [(round(c + x * ss), round(c + y * ss)) for x, y in points]

    # Блок подачи боеприпасов и противовес сзади корпуса
    pygame.draw.rect(surf, (38, 46, 58), box(-21, 14, 42, 18), border_radius=4 * ss)
    pygame.draw.rect(surf, (88, 102, 122), box(-21, 14, 42, 18), width=ss, border_radius=4 * ss)
    pygame.draw.rect(surf, (196, 142, 42), box(-15, 23, 30, 5), border_radius=2 * ss)
    for x in (-11, -3, 5):
        pygame.draw.line(surf, (70, 52, 20), (c + x * ss, c + 23 * ss), (c + x * ss, c + 28 * ss), ss)

    # Откат стволов при выстреле (плавно возвращаются на место)
    recoil_px = (recoil_step / 7.0) * 6.5
    dy = recoil_px

    # Два тяжёлых ствола с жаровыми рубашками, рёбрами охлаждения и дульными тормозами
    for bx in (-6.2, 6.2):
        x0 = bx - 3.1
        # Внешний тёмный контур и стальной корпус ствола
        pygame.draw.rect(surf, (20, 26, 34), box(x0 - 0.8, -47 + dy, 7.8, 39), border_radius=2 * ss)
        pygame.draw.rect(surf, (96, 110, 128), box(x0, -46 + dy, 6.2, 37))
        # Цилиндрический блик металла слева и затенение справа
        pygame.draw.rect(surf, (178, 194, 214), box(x0 + 0.8, -45 + dy, 1.7, 35))
        pygame.draw.rect(surf, (58, 68, 82), box(x0 + 4.6, -45 + dy, 1.6, 35))
        # Кожух охлаждения в нижней части ствола
        pygame.draw.rect(surf, (46, 56, 70), box(x0 - 1.5, -31 + dy, 9.2, 20), border_radius=2 * ss)
        pygame.draw.rect(surf, (120, 138, 160), box(x0 - 1.5, -31 + dy, 9.2, 20), width=ss, border_radius=2 * ss)
        for vy in (-28, -23, -18):
            pygame.draw.line(surf, (18, 24, 32), (c + (x0 + 1.5) * ss, c + (vy + dy) * ss),
                             (c + (x0 + 4.7) * ss, c + (vy + dy) * ss), max(ss, round(1.3 * ss)))
        # Массивный дульный тормоз с тёмным каналом ствола
        pygame.draw.rect(surf, (52, 62, 76), box(x0 - 1.8, -49 + dy, 9.8, 7), border_radius=1 * ss)
        pygame.draw.rect(surf, (142, 160, 182), box(x0 - 1.8, -49 + dy, 9.8, 7), width=ss, border_radius=1 * ss)
        pygame.draw.rect(surf, (16, 20, 28), box(x0 - 0.2, -48.2 + dy, 6.6, 2.2))

    # Соединительная планка и мантлет (броня корпуса перекрывает хвостовики стволов)
    pygame.draw.rect(surf, (48, 58, 72), box(-15, -14 + dy * 0.5, 30, 9), border_radius=3 * ss)
    pygame.draw.rect(surf, (112, 128, 148), box(-15, -14 + dy * 0.5, 30, 9), width=ss, border_radius=3 * ss)

    # Мощная угловатая бронированная башня с фасками
    body = [(-22, 15), (-25, 3), (-20, -11), (-10, -16), (10, -16), (20, -11), (25, 3), (22, 15)]
    pygame.draw.polygon(surf, (62, 74, 90), poly(body))
    # Верхняя светлая бронеплита и боковые щёки
    top_plate = [(-16, -10), (-8, -14), (8, -14), (16, -10), (12, -3), (-12, -3)]
    pygame.draw.polygon(surf, (106, 122, 144), poly(top_plate))
    pygame.draw.polygon(surf, (44, 53, 67), poly([(-22, 3), (-17, -4), (-15, 13), (-20, 13)]))
    pygame.draw.polygon(surf, (40, 49, 62), poly([(22, 3), (17, -4), (15, 13), (20, 13)]))
    # Боевой оранжевый опознавательный шеврон
    pygame.draw.polygon(surf, (224, 154, 48), poly([(-12, 7), (12, 7), (10, 11), (-10, 11)]))
    # Центральный мантлет и цапфы
    pygame.draw.rect(surf, (38, 47, 60), box(-12, -15, 24, 17), border_radius=3 * ss)
    pygame.draw.rect(surf, (135, 153, 176), box(-12, -15, 24, 17), width=ss, border_radius=3 * ss)
    for sx in (-20, 20):
        scx, scy = round(c + sx * ss), round(c + 4 * ss)
        pygame.draw.circle(surf, (34, 42, 54), (scx, scy), 4 * ss)
        pygame.draw.circle(surf, (128, 145, 166), (scx, scy), 3 * ss)
        pygame.draw.circle(surf, (52, 62, 76), (scx, scy), ss)
    # Корпусные швы
    pygame.draw.polygon(surf, (26, 33, 44), poly(body), width=ss)

    # Оптический дальномер с голубой линзой на верхней плите
    ox, oy = round(c + 10 * ss), round(c - 9 * ss)
    pygame.draw.circle(surf, (22, 30, 40), (ox, oy), 4 * ss)
    pygame.draw.circle(surf, (65, 220, 255), (ox, oy), 2.6 * ss)
    pygame.draw.circle(surf, (225, 255, 255), (ox - ss, oy - ss), max(1, ss))

    return pygame.transform.smoothscale(surf, (_SPRITE_SIZE, _SPRITE_SIZE))


def get_pivot_position(x: int, base_top: int) -> tuple[int, int]:
    return (x, base_top - _PIVOT_Y_OFFSET)


def _max_turret_range() -> float:
    """Радиус наведения турели — половина ширины текущего экрана (не вся карта)."""
    disp = pygame.display.get_surface()
    sw = disp.get_width() if disp else 1920
    return sw * TURRET_RANGE_SCREEN_FRACTION


class Turret:
    """Тяжёлая турель на фундаменте: 100% уничтожает астероиды в радиусе половины экрана, по кораблям наводится долго."""

    def __init__(self, slot_index: int, rng: random.Random | None = None) -> None:
        self.slot_index = slot_index
        self.rng = rng or random.Random()
        self.last_shot = -TURRET_FIRE_INTERVAL_MS  # готова к бою сразу после постройки
        self.angle = -math.pi / 2
        self.target_angle = self.angle
        self.target_pos: tuple[int, int] | None = None
        self.locked = False
        self.target_is_ship = False
        self.recoil = 0.0
        self.flash_until = 0
        self.beam_end: tuple[int, int] | None = None
        self.beam_until = 0
        self.beam_was_miss = False
        self.shots_fired = 0
        self.shots_hit = 0
        self.shots_missed = 0
        self._interval = TURRET_FIRE_INTERVAL_MS
        self._last_update_ms: int | None = None
        self._ship_track_id: int | None = None
        self._ship_lock_ms: float = 0.0

    @property
    def interval(self) -> int:
        return self._interval

    def muzzle_position(self, origin: tuple[int, int]) -> tuple[int, int]:
        reach = _BARREL_LENGTH - self.recoil * 6.5
        return (
            round(origin[0] + math.cos(self.angle) * reach),
            round(origin[1] + math.sin(self.angle) * reach),
        )

    def update(
        self,
        now: int,
        origin: tuple[int, int],
        asteroids: list[Asteroid],
        enemies: list | None = None,
    ):
        """Наводит ствол и стреляет. Возвращает цель, которой нанесён урон (или None)."""
        if self._last_update_ms is None:
            dt_s = 1.0 / 60.0
        else:
            dt_s = min(0.08, max(0.0, (now - self._last_update_ms) / 1000.0))
        self._last_update_ms = now
        self.recoil = max(0.0, self.recoil - dt_s * 5.5)

        ox, oy = origin
        best = None
        best_is_ship = False
        best_dist = float("inf")

        max_range = _max_turret_range()

        # Турель в первую очередь надёжно сбивает астероиды в радиусе половины экрана
        for a in asteroids:
            if a.hp <= 0:
                continue
            dist = math.hypot(a.rect.centerx - ox, a.rect.centery - oy)
            if TURRET_MIN_RANGE <= dist <= max_range and dist < best_dist:
                best_dist = dist
                best = a
                best_is_ship = False

        # По кораблям врага стреляет, когда рядом нет астероидов, и лишь с шансом попадания 50%
        if best is None:
            for e in (enemies or []):
                if getattr(e, "hp", 0) <= 0:
                    continue
                dist = math.hypot(e.rect.centerx - ox, e.rect.centery - oy)
                if TURRET_MIN_RANGE <= dist <= max_range and dist < best_dist:
                    best_dist = dist
                    best = e
                    best_is_ship = True

        if best is not None:
            self.target_is_ship = best_is_ship
        self._interval = TURRET_SHIP_INTERVAL_MS if best_is_ship else TURRET_FIRE_INTERVAL_MS
        turn_speed = TURRET_SHIP_TURN_SPEED if best_is_ship else TURRET_TURN_SPEED
        turn_step = turn_speed * dt_s
        self.locked = False

        if best is not None:
            self.target_pos = best.rect.center
            self.target_angle = math.atan2(best.rect.centery - oy, best.rect.centerx - ox)
            self.angle = _rotate_towards(self.angle, self.target_angle, turn_step)
            aim_error = abs(_wrap_angle(self.target_angle - self.angle))

            if best_is_ship:
                # По кораблям наводятся долго: медленный доворот ствола и обязательное удержание цели в прицеле
                if self._ship_track_id != id(best):
                    self._ship_track_id = id(best)
                    self._ship_lock_ms = 0.0
                if aim_error <= TURRET_AIM_TOLERANCE:
                    self._ship_lock_ms += dt_s * 1000.0
                else:
                    self._ship_lock_ms = max(0.0, self._ship_lock_ms - dt_s * 2000.0)
                self.locked = (
                    aim_error <= TURRET_AIM_TOLERANCE
                    and self._ship_lock_ms >= TURRET_SHIP_LOCK_MS
                )
            else:
                self._ship_track_id = None
                self._ship_lock_ms = 0.0
                self.locked = aim_error <= TURRET_AIM_TOLERANCE

            if self.locked and now - self.last_shot >= self.interval:
                self.last_shot = now
                self.recoil = 1.0
                self.flash_until = now + 60
                self.beam_until = now + 105
                self.shots_fired += 1

                if best_is_ship:
                    if self.rng.random() >= TURRET_SHIP_HIT_CHANCE:
                        # 50% промахов по кораблю: трассер уходит мимо цели без урона
                        self.shots_missed += 1
                        self.beam_was_miss = True
                        side_sign = self.rng.choice((-1.0, 1.0))
                        side_off = side_sign * self.rng.uniform(45.0, 95.0)
                        reach = best_dist + self.rng.uniform(15.0, 65.0)
                        fwd_x, fwd_y = math.cos(self.angle), math.sin(self.angle)
                        px, py = -fwd_y, fwd_x
                        self.beam_end = (
                            round(ox + fwd_x * reach + px * side_off),
                            round(oy + fwd_y * reach + py * side_off),
                        )
                        return None

                    self.beam_was_miss = False
                    if getattr(best, "shield", 0) > 0 and hasattr(best, "SHIELD_RX"):
                        vx, vy = ox - best.x, oy - best.y
                        norm = math.hypot(vx / best.SHIELD_RX, vy / best.SHIELD_RY) or 1.0
                        ex = best.x + (vx / norm)
                        ey = best.y + (vy / norm)
                        self.beam_end = (round(ex), round(ey))
                    else:
                        self.beam_end = best.rect.center
                    self.shots_hit += 1
                    best.take_damage(TURRET_SHIP_DAMAGE, now, self.beam_end)
                    return best

                # По астероидам — 100% попадание и гарантированное уничтожение одним выстрелом
                self.beam_was_miss = False
                self.beam_end = best.rect.center
                self.shots_hit += 1
                best.hp -= max(TURRET_DAMAGE, best.hp)
                return best
        else:
            self.target_pos = None
            self._ship_track_id = None
            self._ship_lock_ms = 0.0
            self.angle = _rotate_towards(self.angle, -math.pi / 2, turn_step * 0.7)
        return None

    def _draw_mount(self, surface: pygame.Surface, x: int, base_top: int) -> None:
        """Неподвижная массивная станина с анкерными болтами и гидравликой."""
        # Мягкая контактная тень на палубе базы
        shadow = pygame.Surface((64, 14), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 130), (0, 0, 64, 14))
        surface.blit(shadow, (x - 32, base_top - 4))

        # Анкерное основание (многоугольный фланец)
        flange = [(x - 27, base_top), (x - 25, base_top - 9), (x - 18, base_top - 15),
                  (x + 18, base_top - 15), (x + 25, base_top - 9), (x + 27, base_top)]
        pygame.draw.polygon(surface, (42, 52, 66), flange)
        pygame.draw.polygon(surface, (125, 144, 168), flange, width=2)

        # Бронированная колонна и кольцевой поворотный венец
        pygame.draw.rect(surface, (52, 64, 80), (x - 18, base_top - 22, 36, 13), border_radius=3)
        pygame.draw.rect(surface, (112, 130, 152), (x - 18, base_top - 22, 36, 13), width=2, border_radius=3)
        pygame.draw.line(surface, (156, 174, 196), (x - 13, base_top - 20), (x + 13, base_top - 20), 2)

        # Световая полоса состояния и анкерные болты
        bar_col = (90, 235, 255) if self.target_pos is not None else (95, 165, 210)
        pygame.draw.rect(surface, bar_col, (x - 10, base_top - 7, 20, 3), border_radius=1)
        for bx in (x - 21, x - 14, x + 14, x + 21):
            pygame.draw.circle(surface, (24, 30, 40), (bx, base_top - 4), 2)
            pygame.draw.circle(surface, (150, 166, 188), (bx, base_top - 4), 1)

    def draw(self, surface: pygame.Surface, x: int, base_top: int, now: int) -> None:
        global _MUZZLE_GLOW
        origin = get_pivot_position(x, base_top)
        ox, oy = origin

        # Линия целеуказателя и угловые метки — рисуем напрямую приглушёнными цветами без полноэкранных оверлеев
        if self.target_pos is not None:
            muzzle = self.muzzle_position(origin)
            if self.target_is_ship:
                sight_col = (78, 168, 192) if self.locked else (46, 92, 118)
            else:
                sight_col = (125, 96, 52) if self.locked else (56, 44, 32)
            pygame.draw.line(surface, sight_col, muzzle, self.target_pos, 1)

            # Индикатор длительного захвата цели по кораблю — видно, что турель ещё наводится
            if self.target_is_ship and not self.locked and self._ship_track_id is not None:
                tx, ty = self.target_pos
                bar_w = 34
                ratio = min(1.0, self._ship_lock_ms / max(1, TURRET_SHIP_LOCK_MS))
                pygame.draw.rect(surface, (16, 22, 34), (tx - bar_w // 2 - 1, ty - 36, bar_w + 2, 6), border_radius=3)
                pygame.draw.rect(surface, (255, 195, 80), (tx - bar_w // 2, ty - 35, max(2, round(bar_w * ratio)), 4), border_radius=2)

            if self.locked:
                tx, ty = self.target_pos
                lb = get_texture("ui/lock_brackets_ship.png" if self.target_is_ship else "ui/lock_brackets_asteroid.png")
                if lb is not None:
                    surface.blit(lb, lb.get_rect(center=(tx, ty)))
                else:
                    r = 33
                    arm = 8
                    col = (120, 230, 245) if self.target_is_ship else (210, 165, 85)
                    for sx in (-1, 1):
                        for sy in (-1, 1):
                            px, py = tx + sx * r, ty + sy * r
                            pygame.draw.line(surface, col, (px - sx * arm, py), (px, py), 2)
                            pygame.draw.line(surface, col, (px, py - sy * arm), (px, py), 2)

        mount_tex = get_texture("units/turret_mount_active.png" if self.target_pos is not None else "units/turret_mount_idle.png")
        if mount_tex is not None:
            surface.blit(mount_tex, (x - 32, base_top - 26))
        else:
            self._draw_mount(surface, x, base_top)

        # Откат для спрайта квантуем по 8 шагам — кадры готового спрайт-листа (либо процедурный кэш)
        recoil_step = max(0, min(7, round(self.recoil * 7)))
        recoil_anim = get_animation("turret_recoil")
        if recoil_anim is not None:
            sprite = recoil_anim["frames"][recoil_step]
        else:
            sprite = _ASSEMBLY_CACHE.get(recoil_step)
            if sprite is None:
                sprite = _build_assembly(recoil_step)
                _ASSEMBLY_CACHE[recoil_step] = sprite
        rotated = pygame.transform.rotozoom(sprite, -math.degrees(self.angle) - 90, 1.0)
        surface.blit(rotated, rotated.get_rect(center=origin))

        # Короткий огненный трассер снаряда и дульная вспышка
        fwd = (math.cos(self.angle), math.sin(self.angle))
        side = (-math.sin(self.angle), math.cos(self.angle))
        if self.beam_end is not None and now < self.beam_until:
            fade = min(1.0, max(0.0, (self.beam_until - now) / 100.0))
            progress = 1.0 - fade
            muzzle = self.muzzle_position(origin)
            ex, ey = self.beam_end
            # Быстрые снаряды-стрихи напрямую на экран (без аллокации полноэкранной RGBA-поверхности)
            outer = (round(235 * fade), round(135 * fade), round(42 * fade))
            core = (round(255 * fade), round(240 * fade), round(200 * fade))
            for off in (-6.2, 6.2):
                bx0 = muzzle[0] + side[0] * off
                by0 = muzzle[1] + side[1] * off
                s0 = max(0.0, progress - 0.30)
                s1 = min(1.0, progress + 0.04)
                a = (round(bx0 + (ex - bx0) * s0), round(by0 + (ey - by0) * s0))
                b = (round(bx0 + (ex - bx0) * s1), round(by0 + (ey - by0) * s1))
                if s1 > s0:
                    pygame.draw.line(surface, outer, a, b, max(1, round(5 * fade)))
                    pygame.draw.line(surface, core, a, b, max(1, round(2 * fade)))
            if progress > 0.75 and not self.beam_was_miss:
                k = fade
                pygame.draw.circle(surface, (round(220 * k), round(155 * k), round(60 * k)), (ex, ey), 7)

        if now < self.flash_until:
            muzzle = self.muzzle_position(origin)
            deg = -math.degrees(self.angle) - 90
            flash_progress = max(0.0, min(0.999, 1.0 - (self.flash_until - now) / 60.0))
            drawn_any = False
            for off in (-6.2, 6.2):
                mx = muzzle[0] + side[0] * off
                my = muzzle[1] + side[1] * off
                drawn_any |= blit_anim_frame(surface, "muzzle_turret", flash_progress * 8, (mx, my),
                                             rot_deg=deg, use_pivot=True)
            if not drawn_any:
                if _MUZZLE_GLOW is None:
                    _MUZZLE_GLOW = get_texture("glows/muzzle_glow.png", alpha=False) or make_glow_texture(32, (255, 165, 55))
                glow = pygame.transform.smoothscale(_MUZZLE_GLOW, (58, 58))
                for off in (-6.2, 6.2):
                    mx = muzzle[0] + side[0] * off
                    my = muzzle[1] + side[1] * off
                    surface.blit(glow, glow.get_rect(center=(round(mx), round(my))), special_flags=pygame.BLEND_RGB_ADD)
                    tip = (mx + fwd[0] * 17, my + fwd[1] * 17)
                    left = (mx - fwd[0] * 3 + side[0] * 6, my - fwd[1] * 3 + side[1] * 6)
                    right = (mx - fwd[0] * 3 - side[0] * 6, my - fwd[1] * 3 - side[1] * 6)
                    pygame.draw.polygon(surface, (255, 155, 45), [tip, left, right])
                    inner = (mx + fwd[0] * 10, my + fwd[1] * 10)
                    pygame.draw.circle(surface, (255, 248, 210), (round(mx), round(my)), 4)
                    pygame.draw.line(surface, (255, 245, 205), (round(mx), round(my)), (round(inner[0]), round(inner[1])), 3)
