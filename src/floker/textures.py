"""Загрузка PNG-текстур и спрайтовых анимаций из папки `textures/` в корне проекта.

Если файл или запись в `manifest.json` отсутствует, функции возвращают None / False —
вызывающий код в этом случае использует процедурную отрисовку (fallback).
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

import pygame

from .paths import resource_dir

TEXTURES_DIR = resource_dir() / "textures"

_image_cache: dict[tuple[str, bool], pygame.Surface | None] = {}
_anim_cache: dict[str, dict | None] = {}
_rot_cache: dict[tuple, pygame.Surface] = {}
_scaled_cache: dict[tuple, pygame.Surface] = {}
_manifest_cache: dict | None = None


def _enabled() -> bool:
    return os.environ.get("FLOKER_IGNORE_TEXTURES") != "1"


def clear_texture_caches() -> None:
    """Сбрасывает кэши загруженных текстур, спрайт-листов и повёрнутых кадров."""
    global _manifest_cache
    _image_cache.clear()
    _anim_cache.clear()
    _rot_cache.clear()
    _scaled_cache.clear()
    _manifest_cache = None


def get_manifest() -> dict:
    """Возвращает содержимое `textures/manifest.json` (пустой словарь, если файла нет)."""
    global _manifest_cache
    if _manifest_cache is None:
        _manifest_cache = {}
        if _enabled():
            path = TEXTURES_DIR / "manifest.json"
            try:
                if path.exists():
                    _manifest_cache = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                _manifest_cache = {}
    return _manifest_cache


def get_texture(rel_path: str, alpha: bool = True) -> pygame.Surface | None:
    """Загружает PNG из `textures/` и кэширует его.

    `alpha=False` используется для аддитивных текстур на чёрном фоне (BLEND_RGB_ADD).
    """
    if not _enabled():
        return None
    key = (rel_path, alpha)
    if key in _image_cache:
        return _image_cache[key]

    surf: pygame.Surface | None = None
    path = TEXTURES_DIR / rel_path
    try:
        if path.exists():
            loaded = pygame.image.load(str(path))
            try:
                surf = loaded.convert_alpha() if alpha else loaded.convert()
            except pygame.error:
                surf = loaded
    except pygame.error:
        surf = None

    _image_cache[key] = surf
    return surf


def get_animation(name: str) -> dict | None:
    """Загружает спрайт-лист по имени анимации из `manifest.json` и режет на кадры."""
    if not _enabled():
        return None
    if name in _anim_cache:
        return _anim_cache[name]

    info = get_manifest().get("animations", {}).get(name)
    result: dict | None = None
    if info:
        fw = int(info["frame_width"])
        fh = int(info["frame_height"])
        count = int(info["frame_count"])
        sheet = get_texture(info["path"], alpha=not bool(info.get("additive")))
        if sheet is not None:
            frames = []
            for i in range(count):
                rect = pygame.Rect(i * fw, 0, fw, fh)
                frames.append(sheet.subsurface(rect).copy())
            pivot = info.get("pivot", (fw / 2.0, fh / 2.0))
            result = {
                "frames": frames,
                "frame_width": fw,
                "frame_height": fh,
                "pivot": (float(pivot[0]), float(pivot[1])),
                "fps": float(info.get("fps", 24)),
                "additive": bool(info.get("additive")),
            }
            for extra_key in ("bob_offsets", "hand_dy", "hand_dx", "stride_px"):
                if extra_key in info:
                    result[extra_key] = info[extra_key]

    _anim_cache[name] = result
    return result


def _get_rotated_frame(
    anim_name: str, frame_idx: int, img: pygame.Surface, rot_deg: float, scale: float
) -> pygame.Surface:
    if abs(scale - 1.0) < 1e-3 and abs(rot_deg) < 0.05:
        return img
    q_deg = round(rot_deg / 2.0) * 2
    q_scale = round(scale, 2)
    key = (anim_name, frame_idx, q_deg, q_scale, img.get_width(), img.get_height())
    cached = _rot_cache.get(key)
    if cached is not None:
        return cached
    out = pygame.transform.rotozoom(img, q_deg, q_scale) if (q_deg or q_scale != 1.0) else img
    if len(_rot_cache) > 1800:
        _rot_cache.clear()
    _rot_cache[key] = out
    return out


def blit_anim_frame(
    surface: pygame.Surface,
    anim_name: str,
    frame_index: float | int,
    pos: tuple[float, float],
    rot_deg: float = 0.0,
    use_pivot: bool = False,
    scale: float = 1.0,
    alpha: float | None = None,
    additive: bool | None = None,
) -> bool:
    """Рисует кадр спрайтовой анимации и возвращает True (или False, если анимации нет).

    `pos` — центр кадра, если `use_pivot=False`, либо мировая точка локальной точки `pivot`
    из манифеста, если `use_pivot=True`. Поворот `rot_deg` — в градусах pygame (rotozoom).
    """
    anim = get_animation(anim_name)
    if not anim or not anim["frames"]:
        return False

    count = len(anim["frames"])
    idx = int(frame_index) % count
    img = anim["frames"][idx]
    img = _get_rotated_frame(anim_name, idx, img, rot_deg, scale)
    rw, rh = img.get_width(), img.get_height()

    if use_pivot:
        px, py = anim["pivot"]
        # Масштабированный и повёрнутый вектор от центра исходного кадра до точки pivot
        ox = (px - anim["frame_width"] / 2.0) * scale
        oy = (py - anim["frame_height"] / 2.0) * scale
        rad = math.radians(rot_deg)
        cr, sr = math.cos(rad), math.sin(rad)
        rx = ox * cr + oy * sr
        ry = -ox * sr + oy * cr
        tx = pos[0] - rx - rw / 2.0
        ty = pos[1] - ry - rh / 2.0
    else:
        tx = pos[0] - rw / 2.0
        ty = pos[1] - rh / 2.0

    use_add = anim["additive"] if additive is None else additive
    flags = pygame.BLEND_RGB_ADD if use_add else 0

    if alpha is not None and alpha < 255:
        img = img.copy()
        a_val = max(0, min(255, round(alpha)))
        if use_add:
            img.fill((a_val, a_val, a_val), special_flags=pygame.BLEND_RGB_MULT)
        else:
            img.set_alpha(a_val)

    surface.blit(img, (round(tx), round(ty)), special_flags=flags)
    return True


def blit_surface_pivot(
    surface: pygame.Surface,
    img: pygame.Surface,
    pivot: tuple[float, float],
    pos: tuple[float, float],
    rot_deg: float = 0.0,
    alpha: float | None = None,
    additive: bool = False,
) -> None:
    """Поворачивает отдельную поверхность и размещает её локальный pivot в точке `pos`."""
    rot = pygame.transform.rotozoom(img, rot_deg, 1.0)
    rw, rh = rot.get_size()
    w, h = img.get_size()
    ox, oy = pivot[0] - w / 2.0, pivot[1] - h / 2.0
    rad = math.radians(rot_deg)
    cr, sr = math.cos(rad), math.sin(rad)
    rx = ox * cr + oy * sr
    ry = -ox * sr + oy * cr
    tx = pos[0] - rx - rw / 2.0
    ty = pos[1] - ry - rh / 2.0

    flags = pygame.BLEND_RGB_ADD if additive else 0
    if alpha is not None and alpha < 255:
        rot = rot.copy()
        a_val = max(0, min(255, round(alpha)))
        if additive:
            rot.fill((a_val, a_val, a_val), special_flags=pygame.BLEND_RGB_MULT)
        else:
            rot.set_alpha(a_val)
    surface.blit(rot, (round(tx), round(ty)), special_flags=flags)


def get_scaled_texture(
    rel_path: str,
    width: int,
    height: int,
    alpha: bool = True,
) -> pygame.Surface | None:
    """Возвращает отмасштабированную копию текстуры из кэша (для частиц, туманностей, иконок)."""
    src = get_texture(rel_path, alpha=alpha)
    if src is None:
        return None
    w, h = max(1, int(width)), max(1, int(height))
    key = ("scaled", rel_path, alpha, w, h)
    out = _scaled_cache.get(key)
    if out is None:
        out = pygame.transform.smoothscale(src, (w, h))
        if len(_scaled_cache) > 1500:
            _scaled_cache.clear()
        _scaled_cache[key] = out
    return out


def get_scaled_surface(
    src: pygame.Surface,
    tag: str,
    width: int,
    height: int,
    alpha_level: int | None = None,
) -> pygame.Surface:
    """Кэшированное масштабирование поверхности по тегу (для частиц, пламени и ореолов)."""
    w, h = max(1, int(width)), max(1, int(height))
    key = ("surf", tag, id(src), w, h, alpha_level)
    out = _scaled_cache.get(key)
    if out is None:
        out = pygame.transform.smoothscale(src, (w, h))
        if alpha_level is not None and alpha_level < 255:
            out = out.copy()
            out.set_alpha(max(0, min(255, alpha_level)))
        if len(_scaled_cache) > 2000:
            _scaled_cache.clear()
        _scaled_cache[key] = out
    return out
