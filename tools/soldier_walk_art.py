"""Скелетная покадровая анимация ходьбы бойца с двухзвенной инверсной кинематикой ног (IK).

Верхняя часть тела (голова, шлем, бронежилет, руки, винтовка, ремень и накидка) берётся из исходного
арт-файла `assets/sprites/soldier_trooper.png`, а ноги состоят из бедра, голени с берцем и наколенника,
вращающихся в тазобедренном и коленном суставах. Стопа в фазе опоры стоит на земле и уходит назад,
в фазе переноса поднимается и переносится вперёд. Корпус слегка наклоняется вперёд и покачивается,
а точные смещения руки для отдельного спрайта винтовки сохраняются в манифест.
"""

from __future__ import annotations

import math
from pathlib import Path

import pygame

# Параметры исходного арта солдата (146×238)
RAW_W, RAW_H = 146, 238
GAME_BODY_H = 49
S_GAME = GAME_BODY_H / RAW_H

# Размещение исходного спрайта внутри холста кадра (в raw-координатах)
OX, OY = 15, 4
FW_RAW, FH_RAW = 180, 252
FRAME_W = round(FW_RAW * S_GAME)   # 37
FRAME_H = round(FH_RAW * S_GAME)   # 52

# Суставы и длины костей (raw-координаты исходного 146×238 арта)
BACK_HIP_X, FRONT_HIP_X = 55.0, 93.0
PELVIS_CENTER = (76.0, 133.0)  # точка, вокруг которой слегка наклоняется корпус
HIP_Y_IMG = 135.0
L_THIGH = 40.0
L_SHIN = 43.0
ANKLE_TO_SOLE = 20.0
GROUND_Y_IMG = 233.0

# Параметры походки
FRAME_COUNT = 8
DUTY = 0.60          # доля цикла опоры стопы на земле
STEP_HALF = 21.0     # размах стопы вперёд/назад от бедра (raw px)
LIFT_HEIGHT = 17.0   # высота переноса стопы в воздухе (raw px)
BOB_AMP = 2.4        # вертикальное покачивание корпуса (raw px)

# Игровые константы хвата винтовки (совпадают с Soldier.HAND_DX / HAND_DY)
GAME_HAND_DX, GAME_HAND_DY = 9.5, -7.0

# Полный ход цикла (2 шага) в игровых пикселях
CYCLE_STRIDE_PX = (4.0 * STEP_HALF) * (FRAME_H / FH_RAW)


def _rot_offset(ox: float, oy: float, rot_deg: float) -> tuple[float, float]:
    """Поворот вектора (ox, oy) при rotozoom(img, rot_deg, 1.0) — проверенная формула pygame."""
    rad = math.radians(rot_deg)
    cr, sr = math.cos(rad), math.sin(rad)
    return (ox * cr + oy * sr, -ox * sr + oy * cr)


def _blit_pivot(canvas: pygame.Surface, part: pygame.Surface, pivot: tuple[float, float],
                pos: tuple[float, float], rot_deg: float) -> None:
    rot = pygame.transform.rotozoom(part, rot_deg, 1.0)
    pw, ph = part.get_size()
    ox, oy = pivot[0] - pw / 2.0, pivot[1] - ph / 2.0
    rx, ry = _rot_offset(ox, oy, rot_deg)
    tx = pos[0] - rx - rot.get_width() / 2.0
    ty = pos[1] - ry - rot.get_height() / 2.0
    canvas.blit(rot, (round(tx), round(ty)))


def _compose_part(w_raw: int, h_raw: int, body: pygame.Surface, mask: pygame.Surface,
                  outline_col: tuple[int, int, int], outline_w_raw: float) -> pygame.Surface:
    """Склеивает цветной слой и маску в единый силуэт с гладким внешним контуром (2x суперсемплинг)."""
    w, h = body.get_size()
    body = body.copy()
    body.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    dark_s = pygame.Surface((w, h), pygame.SRCALPHA)
    dark_s.fill((*outline_col, 255))
    dark_s.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    outline_layer = pygame.Surface((w, h), pygame.SRCALPHA)
    rad = outline_w_raw * 2.0
    for i in range(24):
        a = math.tau * i / 24
        outline_layer.blit(dark_s, (round(math.cos(a) * rad), round(math.sin(a) * rad)))
    outline_layer.blit(body, (0, 0))
    return pygame.transform.smoothscale(outline_layer, (w_raw, h_raw))


def _make_thigh(dark: bool) -> pygame.Surface:
    """Бедро (сырьё 48×64, тазобедренный шарнир в (24, 12), колено в (24, 52))."""
    ss = 2
    w, h = 48 * ss, 64 * ss

    def P(x, y):
        return (round(x * ss), round(y * ss))

    base = (46, 51, 59) if dark else (80, 87, 97)
    hi = (60, 66, 75) if dark else (104, 112, 124)
    shade = (34, 38, 45) if dark else (60, 67, 76)

    pts = [(9, 10), (39, 10), (40, 25), (38, 52), (34, 58), (14, 58), (10, 52), (8, 25)]
    body = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(body, base, [P(x, y) for x, y in pts])
    pygame.draw.circle(body, base, P(24, 15), round(15 * ss))
    pygame.draw.circle(body, base, P(24, 50), round(12.5 * ss))
    pygame.draw.polygon(body, hi, [P(12, 12), P(22, 10), P(20, 32), P(11, 36)])
    pygame.draw.polygon(body, shade, [P(32, 14), P(39, 20), P(37, 44), P(29, 40)])
    pygame.draw.polygon(body, base, [P(13, 20), P(25, 16), P(30, 28), P(18, 34)])

    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), [P(x, y) for x, y in pts])
    pygame.draw.circle(mask, (255, 255, 255, 255), P(24, 15), round(15 * ss))
    pygame.draw.circle(mask, (255, 255, 255, 255), P(24, 50), round(12.5 * ss))
    return _compose_part(48, 64, body, mask, (20, 23, 29), 2.2)


def _make_shin(dark: bool) -> pygame.Surface:
    """Голень с берцем (сырьё 60×84, колено в (24, 10), щиколотка (24, 53), подошва на y=73)."""
    ss = 2
    w, h = 60 * ss, 84 * ss

    def P(x, y):
        return (round(x * ss), round(y * ss))

    base = (45, 50, 58) if dark else (79, 86, 96)
    hi = (58, 64, 72) if dark else (104, 112, 123)
    shade = (33, 37, 44) if dark else (60, 67, 76)

    pants_pts = [(10.5, 6), (37.5, 6), (39, 22), (34.5, 44), (33, 55), (15, 55), (13, 44), (9.5, 22)]
    shin_s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(shin_s, base, [P(x, y) for x, y in pants_pts])
    pygame.draw.circle(shin_s, base, P(24, 13), round(13 * ss))
    pygame.draw.polygon(shin_s, hi, [P(12, 8), P(21, 7), P(20, 50), P(14, 50)])
    pygame.draw.polygon(shin_s, shade, [P(30, 8), P(37, 12), P(34, 52), P(28, 50)])
    # Один тёмный ремешок под коленом (как на арте бойца)
    pygame.draw.rect(shin_s, (25, 29, 35), (round(10 * ss), round(22 * ss), round(29 * ss), round(4.5 * ss)))

    boot_s = pygame.Surface((w, h), pygame.SRCALPHA)
    shaft_pts = [(15, 46), (32, 46), (33, 63), (13, 63)]
    pygame.draw.polygon(boot_s, (38, 42, 50), [P(x, y) for x, y in shaft_pts])
    foot_pts = [(13, 53), (32, 53), (34, 59), (43, 65), (47.5, 70), (47, 73.5),
                (7.5, 73.5), (8.5, 67), (12, 61)]
    pygame.draw.polygon(boot_s, (45, 50, 58), [P(x, y) for x, y in foot_pts])
    pygame.draw.polygon(boot_s, (76, 84, 96), [P(15, 54), P(22, 54), P(24, 68), P(12, 68)])
    pygame.draw.line(boot_s, (120, 128, 142), P(24, 61), P(42, 68), ss)
    pygame.draw.rect(boot_s, (15, 17, 23), (round(7 * ss), round(71 * ss), round(40 * ss), round(3.5 * ss)))

    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), [P(x, y) for x, y in pants_pts])
    pygame.draw.circle(mask, (255, 255, 255, 255), P(24, 13), round(13 * ss))
    pygame.draw.polygon(mask, (255, 255, 255, 255), [P(x, y) for x, y in shaft_pts])
    pygame.draw.polygon(mask, (255, 255, 255, 255), [P(x, y) for x, y in foot_pts])

    body = pygame.Surface((w, h), pygame.SRCALPHA)
    body.blit(boot_s, (0, 0))
    body.blit(shin_s, (0, 0))
    return _compose_part(60, 84, body, mask, (18, 21, 27), 2.1)


def _make_knee_pad(dark: bool) -> pygame.Surface:
    ss = 3
    size = 32 * ss
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    r = round(10.5 * ss)
    main_col = (28, 32, 38) if dark else (42, 47, 55)
    pygame.draw.circle(s, main_col, (c, c), r)
    pygame.draw.circle(s, (60, 67, 78), (c - round(1.5 * ss), c - round(1.5 * ss)), round(r * 0.64))
    pygame.draw.circle(s, main_col, (c, c), round(r * 0.42))
    pygame.draw.circle(s, (16, 19, 25), (c, c), r, width=3 * ss)
    return pygame.transform.smoothscale(s, (32, 32))


def _make_upper_body(raw_img: pygame.Surface) -> pygame.Surface:
    mask = pygame.Surface((RAW_W, RAW_H), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, RAW_W, 127))
    # Поясница/таз чуть ниже — прикрывает верхушки бёдер
    pygame.draw.rect(mask, (255, 255, 255, 255), (56, 127, 88, 5))
    cape_poly = [(38, 118), (56, 120), (56, 180), (26, 180), (2, 160), (22, 136)]
    pygame.draw.polygon(mask, (255, 255, 255, 255), cape_poly)

    upper = raw_img.copy()
    upper.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return upper


def _solve_ik(hx: float, hy: float, ax: float, ay: float) -> tuple[float, float]:
    """Колено сгибается вперёд (+x, к направлению движения бойца)."""
    dx, dy = ax - hx, ay - hy
    d = math.hypot(dx, dy)
    d_min = abs(L_THIGH - L_SHIN) + 0.5
    d_max = L_THIGH + L_SHIN - 0.8
    dc = max(d_min, min(d_max, d))
    if d > 1e-6 and d != dc:
        ax = hx + dx / d * dc
        ay = hy + dy / d * dc
        d = dc

    phi = math.atan2(ax - hx, ay - hy)
    cos_a = (L_THIGH ** 2 + d ** 2 - L_SHIN ** 2) / (2.0 * L_THIGH * d)
    alpha = math.acos(max(-1.0, min(1.0, cos_a)))
    thigh_ang = phi + alpha
    kx = hx + math.sin(thigh_ang) * L_THIGH
    ky = hy + math.cos(thigh_ang) * L_THIGH
    return kx, ky


def _foot_target(p: float) -> tuple[float, float]:
    if p < DUTY:
        u = p / DUTY
        return STEP_HALF * (1.0 - 2.0 * u), 0.0
    u = (p - DUTY) / (1.0 - DUTY)
    s = u * u * (3.0 - 2.0 * u)
    rel_x = STEP_HALF * (-1.0 + 2.0 * s)
    lift = LIFT_HEIGHT * math.sin(math.pi * u)
    return rel_x, lift


def build_soldier_walk_frames(trooper_path: Path) -> tuple[list[pygame.Surface], dict]:
    """Возвращает (8 кадров RGBA размера FRAME_W×FRAME_H, метаданные манифеста)."""
    raw_img = pygame.image.load(str(trooper_path)).convert_alpha()
    upper = _make_upper_body(raw_img)
    upper_piv = (RAW_W / 2.0, RAW_H / 2.0)
    # Точка таза внутри поверхности upper (без сдвига на холст кадра)
    c_in_upper = (PELVIS_CENTER[0], PELVIS_CENTER[1])

    thigh_back = _make_thigh(dark=True)
    shin_back = _make_shin(dark=True)
    thigh_front = _make_thigh(dark=False)
    shin_front = _make_shin(dark=False)
    kp_back = _make_knee_pad(dark=True)
    kp_front = _make_knee_pad(dark=False)

    sx_f = FRAME_W / FW_RAW
    sy_f = FRAME_H / FH_RAW
    # Pivot кадра = центр исходного спрайта (73, 119) -> позиционирование совпадает со стоящим солдатом
    p0_canvas = (OX + 73.0, OY + 119.0)
    pivot_x_game = p0_canvas[0] * sx_f
    pivot_y_game = p0_canvas[1] * sy_f

    # Исходная точка хвата винтовки в координатах исходного спрайта
    h0_img = (73.0 + GAME_HAND_DX / S_GAME, 119.0 + GAME_HAND_DY / S_GAME)

    frames = []
    bob_offsets = []
    hand_dx_list = []
    hand_dy_list = []

    for i in range(FRAME_COUNT):
        phase = i / FRAME_COUNT
        bob_y = BOB_AMP * math.cos(2.0 * math.tau * phase)
        bob_offsets.append(round(bob_y * sy_f, 3))
        lean_deg = -5.5 + 1.3 * math.cos(2.0 * math.tau * phase + 0.4)  # лёгкий наклон корпуса вперёд

        canvas = pygame.Surface((FW_RAW, FH_RAW), pygame.SRCALPHA)
        ground_ankle_y = (GROUND_Y_IMG - ANKLE_TO_SOLE) + OY

        legs = [
            (BACK_HIP_X + OX, 0.5, thigh_back, shin_back, kp_back),
            (FRONT_HIP_X + OX, 0.0, thigh_front, shin_front, kp_front),
        ]
        for hip_x, phase_off, thigh_img, shin_img, kp_img in legs:
            p = (phase + phase_off) % 1.0
            rel_x, lift = _foot_target(p)
            hx = hip_x
            hy = HIP_Y_IMG + OY + bob_y
            ax = hx + rel_x
            ay = ground_ankle_y - lift

            kx, ky = _solve_ik(hx, hy, ax, ay)
            b_thigh = math.degrees(math.atan2(kx - hx, ky - hy))
            b_shin = math.degrees(math.atan2(ax - kx, ay - ky))

            _blit_pivot(canvas, thigh_img, (24.0, 12.0), (hx, hy), b_thigh)
            _blit_pivot(canvas, shin_img, (24.0, 10.0), (kx, ky), b_shin)
            canvas.blit(kp_img, kp_img.get_rect(center=(round(kx), round(ky))))

        # Наклоняем верх тела вокруг точки таза и размещаем с учётом вертикального покачивания
        up_rot = pygame.transform.rotozoom(upper, lean_deg, 1.0)
        ox_c, oy_c = c_in_upper[0] - upper_piv[0], c_in_upper[1] - upper_piv[1]
        rx_c, ry_c = _rot_offset(ox_c, oy_c, lean_deg)
        target_cx = PELVIS_CENTER[0] + OX
        target_cy = PELVIS_CENTER[1] + OY + bob_y
        tx_u = target_cx - rx_c - up_rot.get_width() / 2.0
        ty_u = target_cy - ry_c - up_rot.get_height() / 2.0
        canvas.blit(up_rot, (round(tx_u), round(ty_u)))

        # Где оказалась рука после наклона и покачивания — в координатах холста кадра
        hand_off_x, hand_off_y = h0_img[0] - PELVIS_CENTER[0], h0_img[1] - PELVIS_CENTER[1]
        hr_x, hr_y = _rot_offset(hand_off_x, hand_off_y, lean_deg)
        hand_canvas_x = target_cx + hr_x
        hand_canvas_y = target_cy + hr_y
        hand_dx_list.append(round((hand_canvas_x - p0_canvas[0]) * sx_f, 3))
        hand_dy_list.append(round((hand_canvas_y - p0_canvas[1]) * sy_f, 3))

        frames.append(pygame.transform.smoothscale(canvas, (FRAME_W, FRAME_H)))

    meta = {
        "pivot": [round(pivot_x_game, 3), round(pivot_y_game, 3)],
        "bob_offsets": bob_offsets,
        "hand_dx": hand_dx_list,
        "hand_dy": hand_dy_list,
        "stride_px": round(CYCLE_STRIDE_PX, 3),
        "fps": 16.0,
    }
    return frames, meta


def build_left_frames(frames: list[pygame.Surface], pivot: list[float], meta: dict) -> tuple[list[pygame.Surface], dict]:
    flipped = [pygame.transform.flip(f, True, False) for f in frames]
    left_meta = dict(meta)
    left_meta["pivot"] = [round(FRAME_W - pivot[0], 3), pivot[1]]
    # При отражении по горизонтали сдвиг руки по X тоже меняет знак относительно центра
    left_meta["hand_dx"] = [-v for v in meta["hand_dx"]]
    left_meta["hand_dy"] = list(meta["hand_dy"])
    return flipped, left_meta
