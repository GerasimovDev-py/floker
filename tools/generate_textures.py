"""Генератор всех PNG-спрайтов и спрайтовых анимаций игры в папку `textures/`.

Запуск из корня репозитория:
    .venv\\Scripts\\python.exe tools\\generate_textures.py

Скрипт использует текущие процедурные модели и игровые объекты как источник внешнего вида
и дополнительно отрисовывает покадровые анимации тех эффектов, которые раньше рисовались кодом.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
# Генератор должен строить спрайты с нуля, а не читать уже сохранённые PNG
os.environ["FLOKER_IGNORE_TEXTURES"] = "1"

sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import pygame  # noqa: E402

from floker.constants import BASE_HEIGHT, FOUNDATION_HEIGHT  # noqa: E402
import floker.sprites as S  # noqa: E402
from floker.entities import turret as T  # noqa: E402
from floker.entities.base import _build_body, _build_foundation  # noqa: E402
from floker.entities.missile import _get_missile_sprite as build_frigate_missile  # noqa: E402
from floker.ui.icons import _build_icon, draw_coin  # noqa: E402
import sprite_art as art  # noqa: E402

OUT = ROOT / "textures"

SUBDIRS = (
    "ships", "units", "projectiles", "asteroids", "buffs", "base",
    "glows", "particles", "anim", "icons", "ui", "planets",
)


def save(surf: pygame.Surface, rel: str) -> None:
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surf, str(path))
    print(f"  {rel:<40} {surf.get_width()}x{surf.get_height()}")


def main() -> None:
    pygame.init()
    pygame.display.set_mode((64, 64))

    OUT.mkdir(exist_ok=True)
    for d in SUBDIRS:
        (OUT / d).mkdir(exist_ok=True)

    animations: dict[str, dict] = {}

    def register_anim(
        name: str,
        sheet: pygame.Surface,
        frame_w: int,
        frame_h: int,
        pivot: tuple[float, float],
        fps: float,
        additive: bool = False,
        extra: dict | None = None,
        path: str | None = None,
    ) -> None:
        rel = path or f"anim/{name}_sheet.png"
        save(sheet, rel)
        entry = {
            "path": rel,
            "frame_width": frame_w,
            "frame_height": frame_h,
            "frame_count": sheet.get_width() // frame_w,
            "pivot": [pivot[0], pivot[1]],
            "fps": fps,
            "additive": additive,
        }
        if extra:
            entry.update(extra)
        animations[name] = entry

    print("=== Корабли и бонус ===")
    player_hd = S.build_player_ship_hd_sprite(320)
    save(player_hd, "ships/player_hd.png")
    save(pygame.transform.smoothscale(player_hd, (80, 80)), "ships/player.png")
    save(S.build_boss_dreadnought_sprite(512, 544), "ships/boss_dreadnought.png")
    save(S.get_enemy_light_sprite(), "ships/enemy_light.png")
    save(S.get_enemy_frigate_sprite(), "ships/enemy_frigate.png")
    save(S.get_frigate_turret_sprite(), "ships/frigate_turret.png")
    save(S.get_buff_sprite(), "buffs/buff_fire_rate.png")

    print("=== Снаряды и ракеты ===")
    S.get_bolt_sprite(-90)  # инициализирует неповёрнутую базу _bolt_base (18x30)
    S.get_enemy_bolt_sprite(-90)
    save(S._bolt_base, "projectiles/bolt_player.png")
    save(S._enemy_bolt_base, "projectiles/bolt_enemy.png")
    save(art.make_player_rocket_sprite(), "projectiles/rocket_player.png")
    save(build_frigate_missile(), "projectiles/missile_frigate.png")

    # Луч телеграфа прицеливания истребителя (указывает вправо, начало в x=6)
    tele = pygame.Surface((168, 16))
    tele.fill((0, 0, 0))
    for d0 in range(0, 156, 20):
        fade = max(0.15, 1.0 - d0 / 180.0)
        col = (round(210 * fade), round(42 * fade), round(68 * fade))
        pygame.draw.line(tele, col, (6 + d0, 8), (min(164, 6 + d0 + 10), 8), 2)
    save(tele, "projectiles/telegraph_beam.png")

    print("=== Астероиды ===")
    import random

    ast_sheet_frames = []
    for i in range(8):
        img, _ = S.build_asteroid_sprite(50, random.Random(1000 + i * 37))
        save(img, f"asteroids/asteroid_{i}.png")
        ast_sheet_frames.append(img)
    sheet = pygame.Surface((125 * 8, 125), pygame.SRCALPHA)
    for i, img in enumerate(ast_sheet_frames):
        sheet.blit(img, (i * 125, 0))
    save(sheet, "asteroids/asteroid_sheet.png")

    print("=== Солдаты и турели ===")
    body_r = S.get_soldier_sprite(False)
    body_l = S.get_soldier_sprite(True)
    save(body_r, "units/soldier_body.png")
    save(body_l, "units/soldier_left.png")
    save(S.get_soldier_rifle_sprite(), "units/soldier_rifle.png")

    # Настоящий цикл шага бойца: скелетные ноги (бедро/голень/стопа) с инверсной кинематикой
    import soldier_walk_art as swa

    walk_frames, walk_meta = swa.build_soldier_walk_frames(ROOT / "assets" / "sprites" / "soldier_trooper.png")
    walk_sheet_s = pygame.Surface((swa.FRAME_W * len(walk_frames), swa.FRAME_H), pygame.SRCALPHA)
    for i, fr in enumerate(walk_frames):
        walk_sheet_s.blit(fr, (i * swa.FRAME_W, 0))

    left_frames, left_meta = swa.build_left_frames(walk_frames, walk_meta["pivot"], walk_meta)
    left_sheet_s = pygame.Surface((swa.FRAME_W * len(left_frames), swa.FRAME_H), pygame.SRCALPHA)
    for i, fr in enumerate(left_frames):
        left_sheet_s.blit(fr, (i * swa.FRAME_W, 0))

    extra_keys = {k: walk_meta[k] for k in ("bob_offsets", "hand_dx", "hand_dy", "stride_px")}
    left_extra_keys = {k: left_meta[k] for k in ("bob_offsets", "hand_dx", "hand_dy", "stride_px")}
    register_anim("soldier_walk", walk_sheet_s, swa.FRAME_W, swa.FRAME_H, walk_meta["pivot"], walk_meta["fps"],
                  extra=extra_keys, path="units/soldier_walk_sheet.png")
    register_anim("soldier_walk_left", left_sheet_s, swa.FRAME_W, swa.FRAME_H, left_meta["pivot"], left_meta["fps"],
                  extra=left_extra_keys, path="units/soldier_walk_left_sheet.png")

    shadow = pygame.Surface((24, 10), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (12, 16, 24, 220), (3, 0, 18, 5))
    save(shadow, "units/soldier_shadow.png")

    # Станины турели (покой / цель захвачена): холст 64x38, точка base_top в локальной y=26
    mt = T.Turret(0)
    m_idle = pygame.Surface((64, 38), pygame.SRCALPHA)
    mt._draw_mount(m_idle, 32, 26)
    save(m_idle, "units/turret_mount_idle.png")
    m_act = pygame.Surface((64, 38), pygame.SRCALPHA)
    mt.target_pos = (100, 100)
    mt._draw_mount(m_act, 32, 26)
    save(m_act, "units/turret_mount_active.png")

    # 8 кадров отката ствольной коробки (вместо процедурной сборки 8 вариантов в кэше)
    recoil_frames = [T._build_assembly(step) for step in range(8)]
    rec_sheet = pygame.Surface((112 * 8, 112), pygame.SRCALPHA)
    for i, fr in enumerate(recoil_frames):
        rec_sheet.blit(fr, (i * 112, 0))
    save(rec_sheet, "units/turret_recoil_sheet.png")
    animations["turret_recoil"] = {
        "path": "units/turret_recoil_sheet.png",
        "frame_width": 112,
        "frame_height": 112,
        "frame_count": 8,
        "pivot": [56, 56],
        "fps": 30,
        "additive": False,
    }

    print("=== База ===")
    # Плитка 40x28: панель с градиентом, швом, заклёпкой и верхним кантом (без боковой «аварийки»)
    body_full = _build_body(120)
    # Панель ровно от шва x=40 до следующего шва x=80 (шов оказывается на x=0 плитки)
    tile_body = body_full.subsurface(pygame.Rect(40, 0, 40, BASE_HEIGHT)).copy()
    save(tile_body, "base/body_tile.png")

    hazard = _build_body(70).subsurface(pygame.Rect(6, 22, 52, 6)).copy()
    save(hazard, "base/hazard_strip.png")

    found = _build_foundation(1216, FOUNDATION_HEIGHT)
    save(found, "base/foundation_tile.png")

    hr = pygame.Surface((120, 12), pygame.SRCALPHA)
    pygame.draw.rect(hr, (30, 38, 50), (0, 4, 120, 5))
    pygame.draw.line(hr, (148, 164, 184), (0, 4), (120, 4), 1)
    pygame.draw.circle(hr, (255, 185, 50), (48, 6), 2)
    save(hr, "base/handrail_tile.png")

    print("=== Свечения (аддитивные, RGB) ===")
    glows = {
        "engine_glow.png": S.make_glow_texture(18, (110, 190, 255)),
        "enemy_engine_glow.png": S.make_glow_texture(32, (255, 135, 30)),
        "gun_glow.png": S.make_glow_texture(18, (255, 45, 85)),
        "buff_glow.png": S.make_glow_texture(34, (255, 175, 35)),
        "fire_glow.png": S.make_glow_texture(64, (255, 120, 30)),
        "purple_glow.png": S.make_glow_texture(64, (140, 40, 230)),
        "muzzle_glow.png": S.make_glow_texture(32, (255, 165, 55)),
        "cyan_glow.png": S.make_glow_texture(20, (60, 200, 255)),
        "nebula_blue.png": S.make_glow_texture(220, (30, 65, 165)),
        "nebula_violet.png": S.make_glow_texture(220, (95, 30, 150)),
        "nebula_teal.png": S.make_glow_texture(200, (20, 95, 110)),
    }
    for fname, g in glows.items():
        save(g, f"glows/{fname}")

    print("=== Спрайты частиц ===")
    for fname, p_surf in art.make_particle_sprites().items():
        save(p_surf, f"particles/{fname}")

    print("=== Спрайтовые анимации эффектов ===")
    # Пламя двигателей (сопло в pivot, язык вниз)
    register_anim(
        "player_thruster",
        art.make_flame_sheet(36, 48, (18, 10), 8, 7.0, 26.0,
                             ((255, 115, 30), (255, 190, 55), (255, 232, 160)), (110, 190, 255), seed=11),
        36, 48, (18, 10), 24.0,
    )
    register_anim(
        "enemy_thruster",
        art.make_flame_sheet(40, 54, (20, 15), 8, 12.0, 30.0,
                             ((240, 110, 20), (255, 210, 50), (255, 248, 195)), (255, 135, 30), seed=21),
        40, 54, (20, 15), 28.0,
    )
    register_anim(
        "frigate_thruster",
        art.make_flame_sheet(32, 46, (16, 14), 8, 11.0, 23.0,
                             ((245, 110, 20), (255, 195, 60), (255, 236, 130)), (255, 135, 30), seed=31),
        32, 46, (16, 14), 26.0,
    )
    register_anim(
        "missile_thruster",
        art.make_flame_sheet(28, 36, (14, 10), 6, 7.5, 15.0,
                             ((255, 140, 30), (255, 195, 80), (255, 235, 170)), (255, 140, 40), seed=41),
        28, 36, (14, 10), 24.0,
    )
    register_anim(
        "rocket_thruster",
        art.make_flame_sheet(28, 42, (14, 11), 8, 8.5, 20.0,
                             ((165, 45, 255), (215, 105, 255), (245, 220, 255)), (170, 60, 255), seed=51),
        28, 42, (14, 11), 24.0,
    )

    register_anim("maneuver_puff", art.make_maneuver_puff_sheet(4, 16), 16, 16, (8, 8), 20.0)

    # Дульные вспышки (направлены вверх, срез дула в pivot)
    register_anim(
        "muzzle_turret",
        art.make_muzzle_sheet("turret", 8, 96, (48, 76), 36.0, ((255, 155, 45), (255, 236, 170))),
        96, 96, (48, 76), 30.0,
    )
    register_anim(
        "muzzle_soldier",
        art.make_muzzle_sheet("soldier", 6, 40, (20, 31), 14.0, ((255, 150, 35), (255, 240, 175))),
        40, 40, (20, 31), 24.0,
    )
    register_anim(
        "muzzle_enemy",
        art.make_muzzle_sheet("enemy", 6, 40, (20, 31), 12.0, ((255, 45, 95), (255, 150, 175))),
        40, 40, (20, 31), 24.0,
    )

    # Накопление заряда вражеских орудий (аддитивный лист)
    register_anim("enemy_charge", art.make_charge_sheet(8, 64), 64, 64, (32, 32), 16.0, additive=True)

    # Взрывы и эффекты попаданий
    register_anim("explosion_fire", art.make_explosion_sheet("fire", 16, 128, seed=42), 128, 128, (64, 64), 28.0)
    register_anim("explosion_asteroid", art.make_explosion_sheet("asteroid", 16, 128, seed=77), 128, 128, (64, 64), 26.0)
    register_anim("explosion_purple", art.make_explosion_sheet("purple", 16, 128, seed=55), 128, 128, (64, 64), 30.0)
    register_anim("hit_spark", art.make_hit_spark_sheet(8, 64), 64, 64, (32, 32), 30.0)
    register_anim("shockwave_fire", art.make_shockwave_sheet((255, 150, 65), 16, 192, max_r=80), 192, 192, (96, 96), 26.0)
    register_anim("shockwave_cyan", art.make_shockwave_sheet((110, 215, 255), 16, 192, max_r=80), 192, 192, (96, 96), 26.0)
    register_anim("shockwave_purple", art.make_shockwave_sheet((205, 95, 255), 16, 192, max_r=80), 192, 192, (96, 96), 26.0)

    # Щиты: вращение дуг фрегата, удар по щиту, разрушение щита, щит неуязвимости игрока
    sh_sheet, sh_piv = art.make_shield_spin_sheet(80, 88, 16)
    register_anim("shield_spin", sh_sheet, sh_piv[0] * 2, sh_piv[1] * 2, sh_piv, 24.0)

    hit_sheet, hit_piv = art.make_shield_hit_sheet(80, 88, 8)
    register_anim("shield_hit", hit_sheet, hit_piv[0] * 2, hit_piv[1] * 2, hit_piv, 24.0)

    br_sheet, br_piv = art.make_shield_break_sheet(80, 88, 12)
    register_anim("shield_break", br_sheet, br_piv[0] * 2, br_piv[1] * 2, br_piv, 20.0)

    register_anim("player_shield", art.make_player_shield_sheet(8, 80), 80, 80, (40, 40), 12.0)
    register_anim("boss_field", art.make_boss_field_sheet(12, 280, 340), 280, 340, (140, 170), 16.0)
    register_anim("boss_drone_spin", S.build_boss_drone_sheet(8, 56), 56, 56, (28, 28), 18.0, path="ships/boss_drone_spin_sheet.png")

    # Пульс баффа, дым и огонь повреждений, маркеры ракет и шахты
    register_anim("buff_pulse", art.make_buff_pulse_sheet(8, 96), 96, 96, (48, 48), 10.0, additive=True)
    register_anim("damage_fire", art.make_damage_fire_sheet(8, 32), 32, 32, (16, 25), 16.0)
    register_anim("smoke_puff", art.make_smoke_sheet(8, 48), 48, 48, (24, 28), 12.0)
    register_anim("missile_marker", art.make_missile_marker_sheet(8, 40), 40, 40, (20, 20), 12.0)
    register_anim("missile_brackets", art.make_missile_brackets_sheet(8, 64), 64, 64, (32, 32), 12.0)
    register_anim("missile_bay", art.make_missile_bay_sheet(6, 24), 24, 24, (12, 12), 12.0)

    print("=== Иконки улучшений, валюты и UI ===")
    icon_keys = (
        "base_hp", "move_speed", "bullet_speed", "fire_rate", "damage", "spread",
        "squad", "repair", "turret", "minigun", "rocket", "cannon", "reroll", "bank",
        "st_hp", "st_speed", "st_bullet", "st_dash_cd", "st_dash_range",
    )
    for key in icon_keys:
        save(_build_icon(key, 96), f"icons/{key}.png")

    coin_s = pygame.Surface((64, 64), pygame.SRCALPHA)
    draw_coin(coin_s, (32, 31), r=24)
    save(coin_s, "icons/coin.png")

    cursor = pygame.Surface((28, 28), pygame.SRCALPHA)
    pygame.draw.circle(cursor, (120, 190, 255, 80), (14, 14), 12, 1)
    pygame.draw.circle(cursor, (190, 225, 255, 255), (14, 14), 10, 2)
    pygame.draw.circle(cursor, (120, 190, 255, 255), (14, 14), 3)
    save(cursor, "ui/cursor.png")

    from floker.ui.station_art import extract_station_from_reference
    save(extract_station_from_reference(ROOT / "example" / "station.png"), "ui/space_station.png")

    for name, col in (("lock_brackets_ship.png", (120, 230, 245)), ("lock_brackets_asteroid.png", (210, 165, 85))):
        lb = pygame.Surface((84, 84), pygame.SRCALPHA)
        for sx in (-1, 1):
            for sy in (-1, 1):
                px, py = 42 + sx * 33, 42 + sy * 33
                pygame.draw.line(lb, col, (px - sx * 8, py), (px, py), 2)
                pygame.draw.line(lb, col, (px, py - sy * 8), (px, py), 2)
        save(lb, f"ui/{name}")

    lock = pygame.Surface((24, 24), pygame.SRCALPHA)
    from floker.ui.galaxy_map import _draw_lock, GalaxyMap, _PLANET_PALETTES
    _draw_lock(lock, (12, 12))
    save(lock, "ui/lock.png")

    print("=== Планеты галактической карты ===")
    for idx, pal in enumerate(_PLANET_PALETTES):
        # Высокое базовое разрешение (радиус 72 -> холст 172×172): игра всегда масштабирует планеты вниз
        save(GalaxyMap._render_planet(72, pal, idx), f"planets/planet_{idx}.png")

    star = pygame.Surface((20, 20), pygame.SRCALPHA)
    sg = art.radial_glow_alpha(9, (120, 150, 230), max_alpha=90, power=1.8)
    star.blit(sg, (1, 1))
    pygame.draw.line(star, (150, 175, 230), (4, 10), (16, 10), 1)
    pygame.draw.line(star, (150, 175, 230), (10, 4), (10, 16), 1)
    pygame.draw.circle(star, (235, 245, 255), (10, 10), 2)
    save(star, "ui/star.png")

    manifest = {
        "version": 1,
        "sprites_dir": "textures/",
        "animations": animations,
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_readme()
    print(f"\nГотово: {len(animations)} анимаций и все спрайты сохранены в {OUT}")


def write_readme() -> None:
    text = """# Текстуры и спрайтовые анимации игры Floker

Все спрайты в формате `.png` и спрайт-листы анимаций находятся в этой папке (`textures/`).
Игра загружает их автоматически через `src/floker/textures.py`. Если какой-либо PNG отсутствует,
движок безопасно возвращается к встроенной процедурной отрисовке этого объекта.

## Структура папок

- `ships/` — корабль игрока («Страж Mk.II»: `player.png` 80×80 для боя и `player_hd.png` 320×320 высокодетальный HD-спрайт с суперсемплингом для ангара и плавного поворота; оба носом вверх), лёгкий истребитель врага (`enemy_light.png`, 64×96),
  тяжёлый фрегат (`enemy_frigate.png`, 128×136), турель фрегата (`frigate_turret.png`, 40×40).
- `units/` — солдаты (`soldier_body.png`, `soldier_left.png`, винтовка `soldier_rifle.png`), тень солдата,
  спрайт-листы ходьбы (`soldier_walk_sheet.png`, `soldier_walk_left_sheet.png`), станина наземной турели
  (`turret_mount_idle.png` / `turret_mount_active.png`, холст 64×38, `base_top` на `y = 26`),
  8 кадров отката турели (`turret_recoil_sheet.png`, кадр 112×112).
- `projectiles/` — лазерный болт игрока (`bolt_player.png`, 18×30, аддитивный на чёрном фоне),
  снаряд врага (`bolt_enemy.png`, 22×34, аддитивный), ракета игрока (`rocket_player.png`, 32×42),
  ракета фрегата (`missile_frigate.png`, 22×38), луч предупреждения о залпе (`telegraph_beam.png`).
- `asteroids/` — 8 вариантов астероида (`asteroid_0.png` … `asteroid_7.png`, 125×125) и общий лист `asteroid_sheet.png`.
- `buffs/` — бейдж баффа скорострельности `buff_fire_rate.png` (56×56).
- `base/` — бесшовные плитки корпуса базы (`body_tile.png` 40×28), фундамента (`foundation_tile.png` 1216×56)
  и переднего поручня (`handrail_tile.png` 120×12), а также аварийная полоса `hazard_strip.png`.
- `glows/` — мягкие аддитивные свечения на чёрном фоне (рисуются с `pygame.BLEND_RGB_ADD`).
- `particles/` — спрайты частиц огня, дыма, камня, металла, искр, фиолетового взрыва и шлейфа ракеты.
- `anim/` — спрайт-листы всех анимаций эффектов (кадры склеены горизонтально слева направо).
- `icons/` — иконки улучшений/оружия (96×96) и монета кредитов (`coin.png`).
- `ui/` — прицел курсора, скобки захвата цели, замок уровня, спрайт яркой звезды и реалистичный спрайт Космической станции (`space_station.png`, извлечённый из референса `example/station.png` с прозрачным фоном).
- `planets/` — 10 планет галактической карты (`planet_0.png` … `planet_9.png`, базовый размер 172×172, радиус сферы 72 в центре; мягкая атмосфера и сглаженные 4x суперсемплингом края).

## Спрайтовые анимации (`manifest.json`)

Файл `manifest.json` описывает каждую анимацию:
`path`, `frame_width`, `frame_height`, `frame_count`, `pivot` (точка привязки внутри кадра),
`fps` и `additive` (признак аддитивного смешивания на чёрном фоне).

Что переведено с кодовой отрисовки на спрайтовые анимации:

- Пламя всех двигателей: `player_thruster`, `enemy_thruster`, `frigate_thruster`, `missile_thruster`, `rocket_thruster`.
- Дульные вспышки и накопление заряда: `muzzle_turret`, `muzzle_soldier`, `muzzle_enemy`, `enemy_charge`, `maneuver_puff`.
- Взрывы, ударные волны и искры: `explosion_fire`, `explosion_asteroid`, `explosion_purple`,
  `shockwave_fire`, `shockwave_purple`, `hit_spark`.
- Энергощиты: `shield_spin` (вращение дуг щита фрегата), `shield_hit` (вспышка попадания),
  `shield_break` (разрушение щита), `player_shield` (щит неуязвимости игрока).
- Повреждения, баффы и маркеры ракет: `damage_fire`, `smoke_puff`, `buff_pulse`, `missile_marker`,
  `missile_brackets`, `missile_bay`.
- Походка солдата: `soldier_walk` и `soldier_walk_left` — 8 кадров скелетного шага с инверсной кинематикой
  ног (бедро, колено, голень и стопа) и наклоном корпуса. В `manifest.json` для них хранятся `bob_offsets`
  и позиции хвата винтовки `hand_dx`/`hand_dy`, чтобы ствол точно оставался в руках на каждом кадре.

## Как перегенерировать

Из корня проекта выполните:

```bash
.venv/Scripts/python.exe tools/generate_textures.py
```

Генератор детерминирован и всегда строит изображения заново (режим `FLOKER_IGNORE_TEXTURES=1`),
поэтому его можно запускать повторно после правок арт-функций.
"""
    (OUT / "README.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
