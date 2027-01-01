"""Система частиц и спрайтовых анимаций: взрывы кораблей и астероидов, сплеш, искры и ударные волны."""

import math
import random

import pygame

from ..sprites import make_glow_texture
from ..textures import blit_anim_frame, get_animation, get_scaled_surface, get_texture

_FIRE_GLOW: pygame.Surface | None = None
_PURPLE_GLOW: pygame.Surface | None = None

_PARTICLE_FILES = {
    "rock": "particles/particle_rock.png",
    "fire": "particles/particle_fire.png",
    "debris": "particles/particle_debris.png",
    "purple": "particles/particle_purple.png",
    "spark": "particles/particle_spark.png",
    "cyan": "particles/particle_spark_cyan.png",
}


def _glow_tex(purple: bool) -> pygame.Surface:
    global _FIRE_GLOW, _PURPLE_GLOW
    if purple:
        if _PURPLE_GLOW is None:
            _PURPLE_GLOW = get_texture("glows/purple_glow.png", alpha=False) or make_glow_texture(64, (140, 40, 230))
        return _PURPLE_GLOW
    if _FIRE_GLOW is None:
        _FIRE_GLOW = get_texture("glows/fire_glow.png", alpha=False) or make_glow_texture(64, (255, 120, 30))
    return _FIRE_GLOW


class ParticleSystem:
    def __init__(self, max_particles: int = 420) -> None:
        self.max_particles = max_particles
        self.particles: list[dict] = []
        self.shockwaves: list[dict] = []
        self.animations: list[dict] = []

    def _add_anim(self, name: str, x: float, y: float, scale: float, life: int) -> None:
        if get_animation(name) is not None:
            self.animations.append({
                "name": name, "x": float(x), "y": float(y), "scale": float(scale),
                "life": life, "max_life": life,
            })
            if len(self.animations) > 48:
                self.animations = self.animations[-48:]

    def add_asteroid_explosion(self, x: float, y: float, size: int = 50, big: bool = False) -> None:
        scale = size / 50.0
        count = 26 if big else 18
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(1.2, 6.8) * scale
            life = random.randint(28, 56)
            is_rock = random.random() < 0.42
            self.particles.append({
                "x": float(x), "y": float(y),
                "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd,
                "life": life, "max_life": life,
                "r": random.uniform(2.0, 5.5) if is_rock else random.uniform(2.0, 6.0),
                "kind": "rock" if is_rock else "fire",
            })
        r1 = size * (1.4 if big else 0.95)
        self.shockwaves.append({
            "x": x, "y": y, "r0": 6, "r1": r1, "life": 20, "max_life": 20,
            "color": (255, 175, 75), "anim": "shockwave_fire", "scale": max(0.3, r1 / 80.0),
        })
        self._add_anim("explosion_asteroid", x, y, scale * (1.2 if big else 1.0), 24)
        self._trim()

    def add_ship_explosion(self, x: float, y: float, big: bool = True) -> None:
        """Взрыв вражеского корабля: анимированный огненный шар, искры и тёмные обломки."""
        for _ in range(34 if big else 20):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(1.5, 8.5)
            life = random.randint(26, 54)
            roll = random.random()
            kind = "debris" if roll < 0.32 else ("fire" if roll < 0.72 else "spark")
            r = random.uniform(2.0, 4.8) if kind == "debris" else random.uniform(2.2, 6.0)
            self.particles.append({
                "x": float(x), "y": float(y),
                "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd,
                "life": life, "max_life": life, "r": r, "kind": kind,
            })
        r1 = 76 if big else 50
        self.shockwaves.append({
            "x": x, "y": y, "r0": 8, "r1": r1, "life": 22, "max_life": 22,
            "color": (255, 115, 65), "anim": "shockwave_fire", "scale": r1 / 80.0,
        })
        self._add_anim("explosion_fire", x, y, 1.12 if big else 0.78, 28)
        self._trim()

    def add_splash_explosion(self, x: float, y: float, radius: int) -> None:
        for _ in range(34):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(2.0, 9.5)
            life = random.randint(24, 48)
            self.particles.append({
                "x": float(x), "y": float(y),
                "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd,
                "life": life, "max_life": life,
                "r": random.uniform(2.5, 6.5), "kind": "purple",
            })
        self.shockwaves.append({
            "x": x, "y": y, "r0": 12, "r1": radius, "life": 24, "max_life": 24,
            "color": (200, 90, 255), "purple": True,
            "anim": "shockwave_purple", "scale": max(0.4, radius / 80.0),
        })
        self._add_anim("explosion_purple", x, y, max(0.85, radius / 95.0), 24)
        self._trim()

    def add_hit_spark(self, x: float, y: float) -> None:
        for _ in range(5):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(1.5, 4.0)
            self.particles.append({
                "x": float(x), "y": float(y),
                "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd,
                "life": 12, "max_life": 12, "r": random.uniform(1.8, 3.0), "kind": "spark",
            })
        self._add_anim("hit_spark", x, y, 0.6, 10)
        self._trim()

    def add_dash_burst(self, x: float, y: float, dir_x: float, dir_y: float) -> None:
        """Энергетический выброс и голубая ударная волна при старте рывка корабля."""
        base_ang = math.atan2(-dir_y, -dir_x)
        for _ in range(20):
            ang = base_ang + random.uniform(-0.75, 0.75)
            spd = random.uniform(4.0, 11.5)
            life = random.randint(12, 22)
            self.particles.append({
                "x": float(x), "y": float(y),
                "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd,
                "life": life, "max_life": life,
                "r": random.uniform(1.8, 3.4), "kind": "cyan",
            })
        self.shockwaves.append({
            "x": x, "y": y, "r0": 10, "r1": 64, "life": 14, "max_life": 14,
            "color": (110, 220, 255), "anim": "shockwave_cyan", "scale": 64 / 80.0,
        })
        self._trim()

    def add_heal_burst(self, x: float, y: float) -> None:
        """Зелёная вспышка и частицы при подборе баффа лечения корабля."""
        for _ in range(18):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(1.2, 4.8)
            life = random.randint(16, 30)
            self.particles.append({
                "x": float(x), "y": float(y),
                "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd - 0.8,
                "life": life, "max_life": life, "r": random.uniform(2.4, 4.6), "kind": "heal",
            })
        self.shockwaves.append({
            "x": x, "y": y, "r0": 6, "r1": 54, "life": 16, "max_life": 16,
            "color": (95, 250, 145),
        })
        self._trim()

    def add_player_hit(self, x: float, y: float) -> None:
        for _ in range(22):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(1.5, 5.0)
            life = random.randint(20, 38)
            self.particles.append({
                "x": float(x), "y": float(y), "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd,
                "life": life, "max_life": life, "r": random.uniform(2.5, 5.0), "kind": "spark",
            })
        self._add_anim("hit_spark", x, y, 0.95, 14)
        self._trim()

    def _trim(self) -> None:
        if len(self.particles) > self.max_particles:
            self.particles = self.particles[-self.max_particles:]
        if len(self.shockwaves) > 20:
            self.shockwaves = self.shockwaves[-20:]

    def clear(self) -> None:
        self.particles.clear()
        self.shockwaves.clear()
        self.animations.clear()

    def _draw_particle_sprite(self, surface: pygame.Surface, p: dict, t: float) -> bool:
        path = _PARTICLE_FILES.get(p["kind"])
        src = get_texture(path) if path is not None else None
        if src is None:
            return False
        kind = p["kind"]
        if kind == "rock":
            d = max(2, round(p["r"] * 2.6 * max(0.25, t)))
        elif kind == "debris":
            d = max(3, round(p["r"] * 3.0))
        elif kind in ("spark", "cyan"):
            d = max(3, round(p["r"] * 3.2))
        else:
            mult = 4.2 if kind == "fire" else 4.0
            d = max(4, round(p["r"] * mult * max(0.2, t)))
        alpha_bucket = max(0, min(255, (round(255 * min(1.0, t * 1.2)) // 32) * 32))
        sp = get_scaled_surface(src, f"part_{kind}", d, d, alpha_bucket)
        surface.blit(sp, sp.get_rect(center=(round(p["x"]), round(p["y"]))))
        return True

    def update_and_draw(self, surface: pygame.Surface) -> None:
        # Сначала аддитивные ореолы и ударные кольца (анимация шоквейва из спрайт-листа)
        alive_sw = []
        for sw in self.shockwaves:
            sw["life"] -= 1
            if sw["life"] <= 0:
                continue
            alive_sw.append(sw)
            t = 1 - sw["life"] / sw["max_life"]
            r = round(sw["r0"] + (sw["r1"] - sw["r0"]) * (1 - (1 - t) ** 2))
            fade = 1 - t
            purple = bool(sw.get("purple"))
            anim_name = sw.get("anim")
            drawn_sw = False
            if anim_name:
                drawn_sw = blit_anim_frame(
                    surface, anim_name, t * 16, (sw["x"], sw["y"]),
                    scale=float(sw.get("scale", 1.0)), additive=False,
                )
            if not drawn_sw:
                gs = int(max(16, r * 2.3 * fade))
                glow = pygame.transform.smoothscale(_glow_tex(purple), (gs, gs))
                surface.blit(glow, glow.get_rect(center=(round(sw["x"]), round(sw["y"]))), special_flags=pygame.BLEND_RGB_ADD)
                col = tuple(round(c * fade) for c in sw["color"])
                pygame.draw.circle(surface, col, (round(sw["x"]), round(sw["y"])), max(2, r), width=max(1, round(5 * fade)))
        self.shockwaves = alive_sw

        # Покадровые взрывы и вспышки попаданий (сами кадры содержат плавное расширение и затухание)
        alive_anims = []
        for a in self.animations:
            a["life"] -= 1
            if a["life"] <= 0:
                continue
            alive_anims.append(a)
            t = 1.0 - a["life"] / a["max_life"]
            anim = get_animation(a["name"])
            count = len(anim["frames"]) if anim else 16
            blit_anim_frame(surface, a["name"], t * count, (a["x"], a["y"]), scale=a["scale"])
        self.animations = alive_anims

        alive = []
        for p in self.particles:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vx"] *= 0.95
            p["vy"] *= 0.95
            p["life"] -= 1
            if p["life"] <= 0:
                continue
            alive.append(p)
            t = p["life"] / p["max_life"]
            if self._draw_particle_sprite(surface, p, t):
                continue
            kind = p["kind"]
            if kind == "rock":
                c = (round(125 * t + 35), round(115 * t + 35), round(110 * t + 35))
                pygame.draw.circle(surface, c, (round(p["x"]), round(p["y"])), max(1, round(p["r"] * t)))
            elif kind == "fire":
                pygame.draw.circle(surface, (round(150 * t), round(35 * t), 10), (round(p["x"]), round(p["y"])), max(1, round(p["r"] * 2.1 * t)))
                pygame.draw.circle(surface, (255, round(150 + 90 * t), round(70 * t)), (round(p["x"]), round(p["y"])), max(1, round(p["r"] * t)))
            elif kind == "debris":
                c = (round(95 * t + 25), round(105 * t + 25), round(125 * t + 25))
                pygame.draw.circle(surface, c, (round(p["x"]), round(p["y"])), max(1, round(p["r"])))
            elif kind == "purple":
                pygame.draw.circle(surface, (round(95 * t), 15, round(165 * t)), (round(p["x"]), round(p["y"])), max(1, round(p["r"] * 2.0 * t)))
                pygame.draw.circle(surface, (round(205 * t), round(95 * t), 255), (round(p["x"]), round(p["y"])), max(1, round(p["r"] * t)))
            elif kind == "cyan":
                pygame.draw.circle(surface, (round(60 * t), round(190 * t), round(255 * t)), (round(p["x"]), round(p["y"])), max(1, round(p["r"] * t)))
            elif kind == "heal":
                pygame.draw.circle(surface, (round(70 * t + 30), round(255 * t), round(125 * t)), (round(p["x"]), round(p["y"])), max(1, round(p["r"] * t)))
            else:
                pygame.draw.circle(surface, (255, round(210 * t + 30), round(110 * t)), (round(p["x"]), round(p["y"])), max(1, round(p["r"])))
        self.particles = alive
