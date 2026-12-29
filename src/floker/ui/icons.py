"""Единый набор чётких векторных иконок для улучшений, валюты, оружия и UI."""

import math

import pygame


def draw_item_icon(surface: pygame.Surface, key: str, center: tuple[int, int], size: int = 48) -> None:
    """Рисует иконку в квадрате размером size вокруг center (суперплавная векторная геометрия)."""
    cx, cy = center
    u = size / 48.0  # масштабный коэффициент от базового размера 48

    def P(x: float, y: float) -> tuple[float, float]:
        return (cx + (x - 24) * u, cy + (y - 24) * u)

    def pts(seq) -> list:
        return [P(x, y) for x, y in seq]

    w_line = max(2, round(3 * u))

    if key == "base_hp":
        shield = pts([(24, 6), (39, 12), (37, 27), (24, 41), (11, 27), (9, 12)])
        pygame.draw.polygon(surface, (35, 125, 75), shield)
        pygame.draw.polygon(surface, (110, 245, 150), shield, w_line)
        pygame.draw.rect(surface, (235, 255, 240), (round(P(21, 13)[0]), round(P(21, 13)[1]), round(6*u), round(22*u)))
        pygame.draw.rect(surface, (235, 255, 240), (round(P(13, 21)[0]), round(P(13, 21)[1]), round(22*u), round(6*u)))
    elif key == "move_speed":
        for off, col in ((0, (75, 150, 225)), (10, (135, 225, 255))):
            pygame.draw.polygon(surface, col, pts([(8 + off, 12), (21 + off, 24), (8 + off, 36), (15 + off, 24)]))
    elif key == "bullet_speed":
        for y_off in (-10, 0, 10):
            pygame.draw.line(surface, (90, 185, 255), P(6, 24 + y_off), P(22, 24 + y_off), w_line)
            pygame.draw.circle(surface, (255, 215, 95), (round(P(32, 24 + y_off)[0]), round(P(32, 24 + y_off)[1])), max(2, round(4 * u)))
    elif key == "fire_rate":
        for y_off in (11, 3, -5):
            pygame.draw.polygon(surface, (255, 185, 70), pts([(10, 29 + y_off), (24, 15 + y_off), (38, 29 + y_off), (24, 23 + y_off)]))
    elif key == "damage":
        star = []
        for i in range(16):
            ang = math.pi * i / 8 - math.pi / 2
            r = (17 if i % 2 == 0 else 7.5) * u
            star.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        pygame.draw.polygon(surface, (255, 110, 105), star)
        pygame.draw.circle(surface, (255, 235, 170), (cx, cy), max(2, round(5 * u)))
    elif key == "spread":
        # Три расходящихся веером луча с пулями
        for dx_t, dy_t in ((-13, -14), (0, -17), (13, -14)):
            pygame.draw.line(surface, (255, 205, 100), P(24, 36), P(24 + dx_t, 24 + dy_t), max(2, round(2.5 * u)))
            pygame.draw.circle(surface, (255, 125, 75), (round(P(24 + dx_t, 22 + dy_t)[0]), round(P(24 + dx_t, 22 + dy_t)[1])), max(2, round(4.5 * u)))
    elif key == "turret":
        pygame.draw.rect(surface, (70, 135, 190), (round(P(10, 32)[0]), round(P(10, 32)[1]), round(28*u), round(9*u)), border_radius=max(1, round(2*u)))
        pygame.draw.line(surface, (135, 225, 255), P(20, 32), P(30, 11), round(5 * u))
        pygame.draw.line(surface, (220, 250, 255), P(20, 32), P(30, 11), max(1, round(2 * u)))
        pygame.draw.circle(surface, (200, 245, 255), (round(P(22, 31)[0]), round(P(22, 31)[1])), max(2, round(5 * u)))
    elif key == "minigun":
        for off in (-9, 0, 9):
            pygame.draw.line(surface, (200, 215, 235), P(24 + off, 8), P(24 + off, 32), round(4.5 * u))
            pygame.draw.line(surface, (255, 245, 210), P(23 + off, 8), P(23 + off, 30), max(1, round(u)))
        pygame.draw.rect(surface, (255, 170, 65), (round(P(10, 29)[0]), round(P(10, 29)[1]), round(28*u), round(9*u)), border_radius=max(1, round(3*u)))
    elif key == "rocket":
        pygame.draw.circle(surface, (125, 40, 195), (cx, cy), round(size * 0.47), width=max(1, round(2*u)))
        pygame.draw.polygon(surface, (225, 155, 255), pts([(24, 6), (33, 20), (31, 31), (17, 31), (15, 20)]))
        pygame.draw.polygon(surface, (255, 235, 255), pts([(24, 10), (28, 20), (20, 20)]))
        pygame.draw.circle(surface, (180, 70, 255), (round(P(24, 37)[0]), round(P(24, 37)[1])), max(2, round(6*u)))
    elif key == "cannon":
        pygame.draw.rect(surface, (85, 120, 165), (round(P(15, 25)[0]), round(P(15, 25)[1]), round(18*u), round(12*u)), border_radius=max(1, round(3*u)))
        pygame.draw.line(surface, (190, 225, 255), P(24, 27), P(24, 8), round(8*u))
        pygame.draw.line(surface, (255, 255, 255), P(23, 25), P(23, 10), max(1, round(2*u)))
    elif key == "reroll":
        # Две дуги со стрелками — иконка обновления
        r = round(15 * u)
        box = pygame.Rect(cx - r, cy - r, r * 2, r * 2)
        pygame.draw.arc(surface, (150, 195, 255), box, math.radians(25), math.radians(195), max(2, round(4*u)))
        pygame.draw.arc(surface, (150, 195, 255), box, math.radians(205), math.radians(15 + 360), max(2, round(4*u)))
        # Наконечники стрелок
        pygame.draw.polygon(surface, (150, 195, 255), pts([(36, 10), (39, 23), (27, 20)]))
        pygame.draw.polygon(surface, (150, 195, 255), pts([(12, 38), (9, 25), (21, 28)]))
    elif key == "bank":
        # Хранилище банка со звездой на дверце
        pygame.draw.rect(surface, (40, 135, 135), (round(P(8, 12)[0]), round(P(8, 12)[1]), round(32*u), round(28*u)), border_radius=max(2, round(5*u)))
        pygame.draw.rect(surface, (130, 250, 235), (round(P(8, 12)[0]), round(P(8, 12)[1]), round(32*u), round(28*u)), width=max(2, round(2.5*u)), border_radius=max(2, round(5*u)))
        pygame.draw.circle(surface, (230, 255, 250), (round(P(24, 26)[0]), round(P(24, 26)[1])), max(2, round(7*u)))
        pygame.draw.circle(surface, (35, 120, 120), (round(P(24, 26)[0]), round(P(24, 26)[1])), max(2, round(4*u)))


def draw_coin(surface: pygame.Surface, center: tuple[int, int], r: int = 12) -> None:
    """Золотая монета кредитов."""
    cx, cy = center
    pygame.draw.circle(surface, (170, 110, 20), (cx, cy), r)
    pygame.draw.circle(surface, (255, 208, 65), (cx, cy), r - 1)
    pygame.draw.circle(surface, (255, 238, 150), (cx, cy), max(2, round(r * 0.62)))
    pygame.draw.line(surface, (170, 110, 20), (cx, cy - round(r * 0.38)), (cx, cy + round(r * 0.38)), max(1, r // 4))
