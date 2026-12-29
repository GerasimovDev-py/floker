"""Отрисовка игрового интерфейса (счёт, волна и стаки баффа)."""

import math

import pygame

from ..systems.waves import WaveManager
from .fonts import draw_text


class Hud:
    def draw(
        self,
        surface: pygame.Surface,
        score: int,
        stacks: int,
        waves: WaveManager,
        now: int,
    ) -> None:
        w = surface.get_width()
        draw_text(surface, f"Счёт: {score}", (12, 10), 28, (235, 242, 255), bold=True, shadow=True)

        if stacks > 0:
            draw_text(
                surface, f"Скорострельность: x{stacks} (стаков: {stacks})", (12, 48),
                21, (255, 205, 100), bold=True, shadow=True,
            )

        draw_text(
            surface, f"Волна {waves.wave}", (w // 2, 10), 30, family="tech", bold=True,
            gradient=((190, 232, 255), (75, 155, 255)), glow=(45, 115, 210), spacing=1, anchor="midtop",
        )

        if waves.in_break:
            seconds_left = max(0, math.ceil((waves.break_ends_at - now) / 1000))
            subtitle = f"Передышка! Следующая через {seconds_left} с"
            color = (255, 200, 115)
        else:
            subtitle = f"Убито: {min(waves.killed, waves.goal)} / {waves.goal}  (в волне {waves.total})"
            color = (180, 195, 215)
        draw_text(surface, subtitle, (w // 2, 46), 20, color, shadow=True, anchor="midtop")

        draw_text(
            surface, "WASD + мышь | Esc — пауза", (w - 12, 12), 19, (175, 188, 208), shadow=True, anchor="topright"
        )
