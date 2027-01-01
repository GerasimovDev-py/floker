"""Активные способности перед уровнем: РОЙ, Энергетический щит и Помощь штурмовика + экран выбора."""

from __future__ import annotations

import math
from collections import deque

import pygame

from .constants import FPS
from .paths import resource_dir
from .sprites import get_frigate_turret_sprite, get_player_rocket_sprite
from .textures import blit_anim_frame
from .ui.fonts import draw_text, text_width
from .ui.theme import draw_button, draw_keycap_hint, draw_panel

ABILITY_ACTIVATE_KEY = pygame.K_e
ABILITY_ACTIVATE_LABEL = "E"

ABILITY_ORDER = ("swarm", "shield", "striker")
ABILITY_INFO: dict[str, dict] = {
    "swarm": {
        "name": "РОЙ",
        "color": (255, 172, 75),
        "cooldown_s": 14.0,
        "desc": "Запускает ракету, которая рассыпается на 16 маленьких ракет. Каждая летит за своей целью — кораблём или астероидом.",
        "stat": "КД: 14 с • 16 мини-ракет",
    },
    "shield": {
        "name": "Энергетический щит",
        "color": (198, 115, 255),
        "cooldown_s": 22.0,
        "desc": "Ставит фиолетовый щит перед кораблём и на базу на 6 с. Блокирует весь вражеский урон и астероиды.",
        "stat": "КД: 22 с • Щит на 6 с",
    },
    "striker": {
        "name": "Помощь штурмовика",
        "color": (90, 195, 255),
        "cooldown_s": 32.0,
        "desc": "Рядом с базой встаёт союзный штурмовик. Его турель очень быстро стреляет синим огнём по вражеским кораблям.",
        "stat": "КД: 32 с • На 22 с",
    },
}

SHIELD_DURATION_S = 6.0
STRIKER_DURATION_S = 22.0
SHIELD_PLAYER_RX = 92
SHIELD_PLAYER_RY = 100
SWARM_MINI_COUNT = 16
SWARM_MINI_DAMAGE = 40
SWARM_MINI_SPEED = 11.5
SWARM_MINI_TURN = 6.5
ALLY_FIRE_INTERVAL_S = 0.105
ALLY_BOLT_DAMAGE = 16
ALLY_BOLT_SPEED = 16.0


def _wrap(a: float) -> float:
    return (a + math.pi) % math.tau - math.pi


_SHTURM_CACHE: pygame.Surface | None = None


def get_shturm_sprite() -> pygame.Surface:
    """Спрайт союзного штурмовика из example/shturm.png с удалённым фоном (только pygame, без PIL)."""
    global _SHTURM_CACHE
    if _SHTURM_CACHE is not None:
        return _SHTURM_CACHE
    path = resource_dir() / "example" / "shturm.png"
    if not path.exists():
        surf = pygame.Surface((86, 130), pygame.SRCALPHA)
        pygame.draw.polygon(surf, (95, 100, 165), [(43, 4), (76, 44), (72, 118), (14, 118), (10, 44)])
        _SHTURM_CACHE = surf
        return surf

    src = pygame.image.load(str(path)).convert_alpha()
    w, h = src.get_size()
    visited = bytearray(w * h)
    q: deque[tuple[int, int]] = deque()

    def bg_like(p) -> bool:
        r, g, b = p[0], p[1], p[2]
        return b <= r + 14  # серо-коричневый фон; синий корпус и циановый огонь не проходят

    for x in range(w):
        for y in (0, h - 1):
            idx = y * w + x
            if not visited[idx] and bg_like(src.get_at((x, y))):
                visited[idx] = 1
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            idx = y * w + x
            if not visited[idx] and bg_like(src.get_at((x, y))):
                visited[idx] = 1
                q.append((x, y))

    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visited[idx] and bg_like(src.get_at((nx, ny))):
                    visited[idx] = 1
                    q.append((nx, ny))

    out = src.copy()
    out.lock()
    for y in range(h):
        row_off = y * w
        for x in range(w):
            if visited[row_off + x]:
                out.set_at((x, y), (0, 0, 0, 0))
    out.unlock()
    bbox = out.get_bounding_rect(min_alpha=10)
    if bbox.width > 4 and bbox.height > 4:
        out = out.subsurface(bbox).copy()
    _SHTURM_CACHE = pygame.transform.smoothscale(out, (86, 130))
    return _SHTURM_CACHE


class SwarmRocket:
    """Материнская ракета роя: летит вперёд и рассыпается на мини-ракеты."""

    def __init__(self, x: float, y: float, angle: float, mini_damage: int = SWARM_MINI_DAMAGE) -> None:
        self.x, self.y = float(x), float(y)
        self.angle = float(angle)
        self.mini_damage = mini_damage
        self.speed = 17.0
        self.fuse_s = 0.42
        self.trail: list[tuple[int, int]] = []

    def update(self, dt_s: float) -> bool:
        self.fuse_s -= dt_s
        self.x += math.cos(self.angle) * self.speed * (dt_s * FPS)
        self.y += math.sin(self.angle) * self.speed * (dt_s * FPS)
        self.trail.append((round(self.x), round(self.y)))
        if len(self.trail) > 12:
            self.trail.pop(0)
        return self.fuse_s <= 0.0

    def draw(self, surface: pygame.Surface) -> None:
        for i, pt in enumerate(self.trail):
            pygame.draw.circle(surface, (255, 150, 60), pt, max(1, 2 + i // 3))
        deg = -math.degrees(self.angle) - 90
        rot = pygame.transform.rotozoom(get_player_rocket_sprite(), deg, 0.85)
        surface.blit(rot, rot.get_rect(center=(round(self.x), round(self.y))))


class SwarmMiniRocket:
    """Маленькая ракета роя с собственной целью (вражеский корабль, дрон босса или астероид)."""

    def __init__(self, x: float, y: float, angle: float, target, damage: int = SWARM_MINI_DAMAGE) -> None:
        self.x, self.y = float(x), float(y)
        self.angle = float(angle)
        self.speed = SWARM_MINI_SPEED
        self.turn_speed = SWARM_MINI_TURN
        self.damage = damage
        self.target = target
        self.life_s = 4.5
        self.rect = pygame.Rect(0, 0, 10, 14)
        self.rect.center = (round(x), round(y))
        self.trail: list[tuple[int, int]] = []

    def _find_new_target(self, targets: list):
        alive = [t for t in targets if getattr(t, "hp", 1) > 0 and getattr(t, "alive", True) is not False]
        if not alive:
            return None
        return min(alive, key=lambda t: (t.rect.centerx - self.x) ** 2 + (t.rect.centery - self.y) ** 2)

    def update(self, targets: list, dt_s: float) -> str:
        """'hit' — попала в свою цель, 'expired' — время вышло, '' — летит."""
        self.life_s -= dt_s
        if self.life_s <= 0:
            return "expired"
        t = self.target
        if t is None or getattr(t, "hp", 1) <= 0 or getattr(t, "alive", True) is False:
            t = self.target = self._find_new_target(targets)
        if t is not None:
            tx, ty = t.rect.center
            desired = math.atan2(ty - self.y, tx - self.x)
            d = _wrap(desired - self.angle)
            step = self.turn_speed * dt_s
            self.angle += max(-step, min(step, d))
        step = self.speed * (dt_s * FPS)
        self.x += math.cos(self.angle) * step
        self.y += math.sin(self.angle) * step
        self.rect.center = (round(self.x), round(self.y))
        self.trail.append((round(self.x), round(self.y)))
        if len(self.trail) > 7:
            self.trail.pop(0)
        if t is not None:
            dist = math.hypot(t.rect.centerx - self.x, t.rect.centery - self.y)
            hit_r = max(t.rect.width, t.rect.height) * 0.42 + 8.0
            if dist <= hit_r or t.rect.colliderect(self.rect):
                return "hit"
        return ""

    def draw(self, surface: pygame.Surface) -> None:
        for i, pt in enumerate(self.trail):
            pygame.draw.circle(surface, (255, 135 + i * 10, 55), pt, max(1, 1 + i // 3))
        deg = -math.degrees(self.angle) - 90
        rot = pygame.transform.rotozoom(get_player_rocket_sprite(), deg, 0.36)
        surface.blit(rot, rot.get_rect(center=self.rect.center))


class AllyBolt:
    """Синий снаряд турели штурмовика (совместим с handle_bullets_vs_enemies)."""

    is_rocket = False
    splash_radius = 0

    def __init__(self, x: float, y: float, angle: float, damage: int = ALLY_BOLT_DAMAGE, speed: float = ALLY_BOLT_SPEED) -> None:
        self.x, self.y = float(x), float(y)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.damage = damage
        self.rect = pygame.Rect(0, 0, 8, 14)
        self.rect.center = (round(x), round(y))

    def update(self) -> None:
        self.x += self.vx
        self.y += self.vy
        self.rect.center = (round(self.x), round(self.y))

    def is_offscreen(self, w: int, h: int) -> bool:
        return self.rect.right < -10 or self.rect.left > w + 10 or self.rect.bottom < -10 or self.rect.top > h + 10

    def draw(self, surface: pygame.Surface) -> None:
        ang = math.atan2(self.vy, self.vx)
        fx, fy = math.cos(ang), math.sin(ang)
        bx, by = self.rect.center
        pygame.draw.circle(surface, (35, 110, 255), (bx, by), 6)
        pygame.draw.line(surface, (60, 185, 255), (round(bx - fx * 9), round(by - fy * 9)), (round(bx + fx * 5), round(by + fy * 5)), 5)
        pygame.draw.line(surface, (215, 250, 255), (round(bx - fx * 6), round(by - fy * 6)), (round(bx + fx * 4), round(by + fy * 4)), 2)


class AllyStriker:
    """Союзный штурмовик рядом с базой с одной быстрой синей турелью по вражеским кораблям."""

    def __init__(self, sw: int, sh: int, side: int = 1, lane_x: float | None = None, bolt_damage: int = ALLY_BOLT_DAMAGE) -> None:
        self.side = 1 if side >= 0 else -1
        self.bolt_damage = bolt_damage
        self.x = float(lane_x if lane_x is not None else (sw * 0.5 + self.side * sw * 0.44))
        self.y = float(sh + 80.0)
        self.home_x = float(lane_x if lane_x is not None else (sw * 0.5 + self.side * min(340.0, sw * 0.25)))
        self.home_y = float(sh * 0.72)
        self.turret_angle = -math.pi / 2
        self.shot_cd = 0.25
        self.age_s = 0.0
        self.flash = 0.0
        self.current_target = None

    def update(
        self, dt_s: float, targets: list, sw: int, sh: int, deck_top: int, exclude_ids: set | None = None
    ) -> list[AllyBolt]:
        self.age_s += dt_s
        self.shot_cd = max(0.0, self.shot_cd - dt_s)
        self.flash = max(0.0, self.flash - dt_s)
        self.home_y = min(self.home_y, deck_top - 125.0)
        bob = math.sin(self.age_s * 2.4 + self.side) * 6.0
        self.x += (self.home_x - self.x) * min(1.0, dt_s * 3.5)
        self.y += (self.home_y + bob - self.y) * min(1.0, dt_s * 3.5)

        best = None
        best_d = float("inf")
        excl = exclude_ids or set()
        valid_targets = [t for t in targets if getattr(t, "hp", 0) > 0 and getattr(t, "alive", True) is not False]
        unclaimed = [t for t in valid_targets if id(t) not in excl]
        # Несколько штурмовиков стараются атаковать РАЗНЫЕ цели (пока живых целей хватает на всех)
        pool_t = unclaimed if unclaimed else valid_targets
        for t in pool_t:
            if getattr(t, "hp", 0) <= 0 or getattr(t, "alive", True) is False:
                continue
            d = math.hypot(t.rect.centerx - self.x, t.rect.centery - self.y)
            if d < best_d and t.rect.centery < deck_top - 20:
                best_d = d
                best = t

        self.current_target = best
        shots: list[AllyBolt] = []
        if best is not None:
            tx, ty = best.rect.center
            des = math.atan2(ty - self.y, tx - self.x)
            diff = _wrap(des - self.turret_angle)
            max_step = 11.0 * dt_s
            self.turret_angle += max(-max_step, min(max_step, diff))
            if self.shot_cd <= 0.0 and abs(diff) < 0.45:
                mx = self.x + math.cos(self.turret_angle) * 34
                my = (self.y - 12) + math.sin(self.turret_angle) * 34
                a = self.turret_angle + math.sin(self.age_s * 53.0) * 0.03
                shots.append(AllyBolt(mx, my, a, damage=self.bolt_damage))
                self.shot_cd = ALLY_FIRE_INTERVAL_S
                self.flash = 0.06
        return shots

    def draw(self, surface: pygame.Surface, now: int) -> None:
        glow_r = round(20 + 4 * math.sin(now * 0.015))
        pygame.draw.circle(surface, (35, 115, 220), (round(self.x), round(self.y + 58)), glow_r)
        pygame.draw.circle(surface, (130, 235, 255), (round(self.x), round(self.y + 58)), max(4, glow_r // 2))
        img = get_shturm_sprite()
        surface.blit(img, img.get_rect(center=(round(self.x), round(self.y))))

        mx, my = self.x, self.y - 12
        trot = pygame.transform.rotozoom(get_frigate_turret_sprite(), -math.degrees(self.turret_angle) - 90, 0.85)
        surface.blit(trot, trot.get_rect(center=(round(mx), round(my))))
        if self.flash > 0:
            gx = mx + math.cos(self.turret_angle) * 30
            gy = my + math.sin(self.turret_angle) * 30
            pygame.draw.circle(surface, (120, 230, 255), (round(gx), round(gy)), 7)
            pygame.draw.circle(surface, (240, 255, 255), (round(gx), round(gy)), 3)


class ActiveAbility:
    def __init__(self, key: str, cooldown_s: float | None = None) -> None:
        self.key = key
        self.cooldown_s = float(ABILITY_INFO[key]["cooldown_s"] if cooldown_s is None else cooldown_s)
        self.cd_left_s = 0.0

    @property
    def ready(self) -> bool:
        return self.cd_left_s <= 0.0

    def trigger_cooldown(self) -> None:
        self.cd_left_s = self.cooldown_s

    def update(self, dt_s: float) -> None:
        self.cd_left_s = max(0.0, self.cd_left_s - dt_s)


def _wrap_text(text: str, max_w: int, size: int) -> list[str]:
    lines: list[str] = []
    cur = ""
    for w in text.split():
        cand = f"{cur} {w}".strip()
        if not cur or text_width(cand, size) <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


class AbilitySelectUI:
    """Экран выбора 1-й из 3 активных способностей сразу после выбора планеты на карте."""

    def __init__(self) -> None:
        self.level = 1
        self.hovered: int | None = None

    def open(self, level: int) -> None:
        self.level = level
        self.hovered = None

    def _cards(self, w: int, h: int) -> list[pygame.Rect]:
        gap = min(30, max(12, int(w * 0.018)))
        cw = min(390, max(225, (w - int(w * 0.10) - 2 * gap) // 3))
        ch = min(470, max(340, int(h * 0.52)))
        total = cw * 3 + gap * 2
        x0 = (w - total) // 2
        y = max(135, (h - ch) // 2 - 10)
        return [pygame.Rect(x0 + i * (cw + gap), y, cw, ch) for i in range(3)]

    def handle_event(self, event: pygame.event.Event, w: int, h: int) -> int | str | None:
        cards = self._cards(w, h)
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_1, pygame.K_KP1):
                return 0
            if event.key in (pygame.K_2, pygame.K_KP2):
                return 1
            if event.key in (pygame.K_3, pygame.K_KP3):
                return 2
            if event.key == pygame.K_ESCAPE:
                return "back"
        elif event.type == pygame.MOUSEMOTION:
            self.hovered = None
            for i, r in enumerate(cards):
                if r.collidepoint(event.pos):
                    self.hovered = i
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(cards):
                if r.collidepoint(event.pos):
                    return i
        return None

    def draw_icon(self, surface: pygame.Surface, key: str, center: tuple[int, int], scale: float = 1.0) -> None:
        cx, cy = center
        if key == "swarm":
            for dx, ang in ((-22, -2.1), (0, -math.pi / 2), (22, -1.04)):
                rot = pygame.transform.rotozoom(get_player_rocket_sprite(), -math.degrees(ang) - 90, 0.48 * scale)
                surface.blit(rot, rot.get_rect(center=(round(cx + dx * scale), round(cy + 4 * scale))))
        elif key == "shield":
            r1, r2 = 28 * scale, 30 * scale
            pts = [(cx + math.cos(math.radians(60 * i - 90)) * r1, cy + math.sin(math.radians(60 * i - 90)) * r2) for i in range(6)]
            pygame.draw.polygon(surface, (78, 30, 130), pts)
            pygame.draw.polygon(surface, (215, 130, 255), pts, width=max(1, round(3 * scale)))
            inner = [(cx + (px - cx) * 0.58, cy + (py - cy) * 0.58) for px, py in pts]
            pygame.draw.polygon(surface, (165, 85, 240), inner)
        else:
            sp = pygame.transform.smoothscale(get_shturm_sprite(), (max(12, round(42 * scale)), max(18, round(62 * scale))))
            surface.blit(sp, sp.get_rect(center=(round(cx), round(cy))))

    def draw(self, surface: pygame.Surface) -> None:
        w, h = surface.get_size()
        ov = pygame.Surface((w, h), pygame.SRCALPHA)
        ov.fill((5, 10, 24, 238))
        surface.blit(ov, (0, 0))
        draw_text(surface, "ВЫБЕРИТЕ АКТИВНУЮ СПОСОБНОСТЬ", (w // 2, 30 if h >= 800 else 16),
                  38 if h >= 800 else 25, family="title", bold=True,
                  gradient=((225, 248, 255), (75, 155, 255)), glow=(45, 130, 255), spacing=1, anchor="midtop")
        draw_text(surface, f"Уровень {self.level} • способность на весь уровень • активация клавишей {ABILITY_ACTIVATE_LABEL}",
                  (w // 2, 90 if h >= 800 else 56), 16 if w >= 1000 else 13, (175, 210, 240), anchor="midtop", shadow=False)

        cards = self._cards(w, h)
        mouse_pos = pygame.mouse.get_pos()
        for i, key in enumerate(ABILITY_ORDER):
            info = ABILITY_INFO[key]
            rect = cards[i]
            col = info["color"]
            hovered = i == self.hovered or rect.collidepoint(mouse_pos)
            draw_panel(surface, rect, accent=col if hovered else tuple(round(c * 0.7) for c in col),
                       alpha=246 if hovered else 236, radius=18)
            badge = pygame.Rect(rect.centerx - 38, rect.top + 16, 76, 76)
            pygame.draw.rect(surface, (18, 24, 40), badge, border_radius=18)
            pygame.draw.rect(surface, col, badge, width=2, border_radius=18)
            self.draw_icon(surface, key, badge.center)

            draw_text(surface, info["name"], (rect.centerx, badge.bottom + 10), 23 if rect.width >= 270 else 19,
                      col, bold=True, anchor="midtop")

            dsz = 15 if rect.width >= 270 else 14
            lines = _wrap_text(info["desc"], rect.width - 30, dsz)[:6]
            dy = badge.bottom + 46
            step = dsz + 5
            for ln in lines:
                draw_text(surface, ln, (rect.centerx, dy), dsz, (210, 222, 242), anchor="midtop", shadow=False)
                dy += step

            stat_y = rect.bottom - 90
            draw_text(surface, info["stat"], (rect.centerx, stat_y), 13 if rect.width >= 270 else 12,
                      (255, 225, 145), bold=True, anchor="midtop", shadow=False)
            draw_button(surface, pygame.Rect(rect.left + 16, rect.bottom - 50, rect.width - 32, 36),
                        f"Выбрать ({i + 1})", accent=col, hover=hovered, size=17 if rect.width >= 260 else 15)

        draw_keycap_hint(surface, [("1/2/3", "выбрать"), ("Мышь", "клик"), ("Esc", "назад")],
                         w // 2, min(h - 24, max(r.bottom for r in cards) + 30), size=14)


def draw_energy_shields(surface: pygame.Surface, base, now: int, player_cx: float, player_cy: float) -> None:
    """Фиолетовые сотовые поля как у линкора: вокруг/перед кораблём игрока и лента над базой."""
    for k, (dx, dy, sc) in enumerate(((-0.42, 0.0, 0.56), (0.42, 0.0, 0.56), (0.0, -0.22, 0.62))):
        px = player_cx + dx * SHIELD_PLAYER_RX
        py = player_cy + dy * SHIELD_PLAYER_RY
        if not blit_anim_frame(surface, "boss_field", (now // 62 + k * 3) % 24, (px, py), scale=sc, alpha=225):
            pygame.draw.circle(surface, (185, 95, 255), (round(px), round(py)), 44, width=3)

    # Щит базы — простая горизонтальная фиолетовая энергетическая полоса во всю ширину базы
    x0, w_bar = base.rect.left, base.rect.width
    cy = base.deck_top - 14
    glow = pygame.Surface((w_bar + 12, 44), pygame.SRCALPHA)
    pulse = round(14 + 6 * math.sin(now * 0.012))
    pygame.draw.rect(glow, (150, 60, 245, 45 + pulse), (0, 8, w_bar + 12, 28), border_radius=12)
    surface.blit(glow, (x0 - 6, cy - 22), special_flags=pygame.BLEND_RGBA_ADD)
    pygame.draw.rect(surface, (140, 48, 235), (x0, cy - 8, w_bar, 16), border_radius=7)
    pygame.draw.rect(surface, (215, 130, 255), (x0, cy - 5, w_bar, 10), border_radius=5)
    pygame.draw.rect(surface, (245, 215, 255), (x0 + 4, cy - 2, max(0, w_bar - 8), 4), border_radius=2)
    # Бегущие блики вдоль полосы
    for k in range(6):
        sx = x0 + int(((now * 0.45 + k * w_bar / 6) % max(1, w_bar - 60)))
        pygame.draw.line(surface, (255, 245, 255), (sx, cy - 5), (sx + 34, cy - 5), 2)
