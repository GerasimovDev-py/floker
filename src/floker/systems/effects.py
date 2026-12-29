"""Система частиц: обломки астероидов, искры, огонь взрывов и вспышки выстрелов."""

import math
import random

import pygame

from ..sprites import make_glow_texture

_FIRE_GLOW: pygame.Surface | None = None
_PURPLE_GLOW: pygame.Surface | None = None


def _glow_tex(purple: bool) -> pygame.Surface:
    global _FIRE_GLOW, _PURPLE_GLOW
    if purple:
        if _PURPLE_GLOW is None:
            _PURPLE_GLOW = make_glow_texture(64, (140, 40, 230))
        return _PURPLE_GLOW
    if _FIRE_GLOW is None:
        _FIRE_GLOW = make_glow_texture(64, (255, 120, 30))
    return _FIRE_GLOW


class ParticleSystem:
    def __init__(self, max_particles: int = 420) -> None:
        self.max_particles = max_particles
        self.particles: list[dict] = []
        self.shockwaves: list[dict] = []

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
        self.shockwaves.append({"x": x, "y": y, "r0": 6, "r1": size * (1.4 if big else 0.95), "life": 20, "max_life": 20, "color": (255, 175, 75)})
        self._trim()

    def add_ship_explosion(self, x: float, y: float, big: bool = True) -> None:
        """Взрыв вражеского корабля: огонь, искры и тёмные металлические обломки без камней."""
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
        self.shockwaves.append({"x": x, "y": y, "r0": 8, "r1": 76 if big else 50, "life": 22, "max_life": 22, "color": (255, 115, 65)})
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
        self.shockwaves.append({"x": x, "y": y, "r0": 12, "r1": radius, "life": 24, "max_life": 24, "color": (200, 90, 255), "purple": True})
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
        self._trim()

    def _trim(self) -> None:
        if len(self.particles) > self.max_particles:
            self.particles = self.particles[-self.max_particles:]
        if len(self.shockwaves) > 20:
            self.shockwaves = self.shockwaves[-20:]

    def clear(self) -> None:
        self.particles.clear()
        self.shockwaves.clear()

    def update_and_draw(self, surface: pygame.Surface) -> None:
        # Сначала аддитивные ореолы и ударные кольца (под частицами обломков)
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
            gs = int(max(16, r * 2.3 * fade))
            glow = pygame.transform.smoothscale(_glow_tex(purple), (gs, gs))
            surface.blit(glow, glow.get_rect(center=(round(sw["x"]), round(sw["y"]))), special_flags=pygame.BLEND_RGB_ADD)
            col = tuple(round(c * fade) for c in sw["color"])
            pygame.draw.circle(surface, col, (round(sw["x"]), round(sw["y"])), max(2, r), width=max(1, round(5 * fade)))
        self.shockwaves = alive_sw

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
            else:
                pygame.draw.circle(surface, (255, round(210 * t + 30), round(110 * t)), (round(p["x"]), round(p["y"])), max(1, round(p["r"])))
        self.particles = alive
