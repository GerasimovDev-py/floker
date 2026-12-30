# Текстуры и спрайтовые анимации игры Floker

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
