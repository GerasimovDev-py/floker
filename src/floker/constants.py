"""Игровые константы: окно, цвета и настройки баланса."""

# Игровое окно
WIDTH, HEIGHT = 1920, 1080
RESOLUTIONS = [(800, 600), (1280, 720), (1600, 900), (1920, 1080), (2560, 1440)]
FPS = 75
TITLE = "Floker"

# Цвета
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (255, 50, 50)
GRAY = (150, 150, 150)
YELLOW = (255, 255, 0)
ORANGE = (255, 170, 0)
DARK_GRAY = (35, 35, 45)
BUTTON_HOVER = (55, 70, 100)
BLUE = (80, 170, 255)

# Мета-прогрессия игрока (уровень и опыт) и Космическая станция
LEVEL_COMPLETE_BANK_BONUS = 200   # бонус в общий банк при переходе на карту после полного прохождения планеты

XP_ASTEROID_KILL = 2              # мало опыта за астероид
XP_FIGHTER_KILL = 8               # чуть больше за истребитель
XP_MISSILE_KILL = 6               # перехваченная ракета
XP_FRIGATE_KILL = 35              # много опыта за тяжёлый фрегат
XP_WAVE_CLEAR_BASE = 20           # бонус опыта за зачистку волны
XP_WAVE_CLEAR_PER_WAVE = 5        # рост бонуса опыта с номером волны
XP_LEVEL_COMPLETE = 300           # крупный бонус опыта за прохождение планеты

STATION_HP_BONUS_PER_LVL = 20         # +HP корабля за уровень улучшения на станции
STATION_SPEED_MULT_PER_LVL = 0.08     # +8% к скорости корабля за уровень
STATION_BULLET_SPEED_PER_LVL = 0.10   # +10% к скорости снарядов за уровень
STATION_DASH_CD_REDUCTION_PER_LVL = 0.06  # -6% к КД дэша за уровень (суммарно не больше -60%)
STATION_DASH_RANGE_PER_LVL = 0.12     # +12% к дальности дэша за уровень
MAX_STATION_UPGRADE_LEVEL = 20

# Сложность: базовая скорость падения (px/кадр) и базовый интервал между спавнами
DEFAULT_DIFFICULTY = "normal"
DIFFICULTY_ORDER = ("easy", "normal", "hard")
DIFFICULTIES = {
    "easy": {"label": "Легко", "asteroid_speed": 1.75, "spawn_interval_ms": 1300},
    "normal": {"label": "Нормально", "asteroid_speed": 2.35, "spawn_interval_ms": 900},
    "hard": {"label": "Сложно", "asteroid_speed": 3.0, "spawn_interval_ms": 720},
}

# Игрок
PLAYER_SPEED = 6
PLAYER_WIDTH = 40
PLAYER_HEIGHT = 40
PLAYER_MAX_HP = 100
PLAYER_HIT_DAMAGE = 20       # урон кораблю от столкновения с астероидом
PLAYER_INVULN_MS = 800       # неуязвимость после удара
PLAYER_ACCEL_RESPONSE = 2.7  # очень тяжёлый инерционный разгон: корабль ощущается массивной баржой
PLAYER_BRAKE_RESPONSE = 1.35 # длинное космическое скольжение: скорость падает вдвое лишь за ~0.5 с

# Дэш (рывок) корабля по Shift
# Режимы выбора направления: "smart" (по WASD, иначе к курсору), "aim" (к прицелу), "away_cursor" (от прицела), "center" (к центру экрана)
DASH_DIRECTION_MODE = "smart"
DASH_DURATION_MS = 175        # длительность самого скачка
DASH_SPEED_PX_S = 1800.0      # начальная скорость рывка (затухает внутри скачка)
DASH_COOLDOWN_MS = 950        # время перезарядки рывка
DASH_INVULN_MS = 215          # короткая неуязвимость на время рывка (проскакивание сквозь угрозу)
CAMERA_SHAKE_DASH_PX = 3      # амплитуда лёгкой отдачи камеры при рывке (0 — выключить)

# Пули
BULLET_SPEED = 10
BULLET_WIDTH = 5
BULLET_HEIGHT = 12
# Базовая тяжёлая пушка получает заметно более быстрые снаряды (×1.8 к базовой скорости)
WEAPON_BULLET_SPEED_MULT = {"cannon": 1.8, "minigun": 1.0, "rocket": 1.0}

# Астероиды
ASTEROID_SPEED = 1
ASTEROID_SIZE = 50  # фиксированный размер в пикселях, не зависит от разрешения экрана
# Структура кампании и волн
TOTAL_WAVES = 15          # волн на планетах 1 и 3 (после последней волны уровень пройден)
PLANET_WAVES = {1: 15, 2: 30, 3: 15}   # планета 2 — 30 волн вместо 15

# Новый враг планеты 2 — «Разбойник» (таранит игрока, делает дэш под снаряды игрока, HP в 2 раза меньше истребителя)
RAIDER_FIRST_WAVE = 3
RAIDER_RAMP_END_WAVE = 10
RAIDER_MAX_PER_WAVE = 10
RAIDER_HP_FRACTION = 0.5
RAIDER_SPEED_PX_S = 225.0
RAIDER_DASH_SPEED_PX_S = 640.0
RAIDER_DASH_DURATION_S = 0.28
RAIDER_DASH_COOLDOWN_S = 1.25
RAIDER_BULLET_DETECT_RANGE = 380.0
RAIDER_TURN_SPEED = 4.2
RAIDER_CREDITS = 10
XP_RAIDER_KILL = 10
TOTAL_LEVELS = 3          # число планет-уровней на галактической карте (3 разных планеты)

# Волны астероидов
WAVE_BASE_COUNT = 8       # астероидов в 1-й волне
WAVE_COUNT_STEP = 3       # прирост числа астероидов за каждую следующую волну: 8, 11, 14, 17...
WAVE_SPEED_STEP = 0.06    # +6% к скорости полёта за волны 1–6
MAX_WAVE_SPEED_MULT = 1.85
ASTEROID_SPEED_FROM_WAVE_7 = 2.6     # с 7-й волны астероиды летят В РАЗЫ быстрее (×2.6 базовой скорости сразу)
ASTEROID_SPEED_STEP_FROM_7 = 0.2     # дальше +0.2× к множителю за каждую волну после 7-й
ASTEROID_MAX_SPEED_FROM_7 = 3.9      # верхний предел множителя на поздних волнах
WAVE_INTERVAL_FACTOR = 0.96  # интервал спавна сокращается на 4% за волну (плотнее поток)
MIN_SPAWN_INTERVAL_MS = 360
WAVE_MISS_ALLOWANCE = 3   # сколько астероидов волны можно пропустить, не потеряв шанс её завершить
WAVE_BREAK_MS = 3000      # передышка между волнами (мс)
FIRST_SPAWN_DELAY_MS = 700

# База внизу экрана
BASE_MAX_HP = 200
BASE_DAMAGE = 10        # урон за каждый пропущенный астероид
BASE_HEIGHT = 28
FOUNDATION_HEIGHT = 36  # металлический фундамент с поручнями поверх корпуса базы
BASE_HP_UPGRADE_AMOUNT = 50

# Астероиды и урон
ASTEROID_HP = 20

# Оружие
WEAPON_NAMES = {"cannon": "Тяжёлая пушка", "minigun": "Пулемёт", "rocket": "Ракетница"}
WEAPON_BASE_DELAY = {"cannon": 400, "minigun": 85, "rocket": 680}
WEAPON_BASE_DAMAGE = {"cannon": 20, "minigun": 8, "rocket": 150}   # базовый урон ракетницы повышен (было 110)
MIN_WEAPON_DELAY = 24          # абсолютный предел задержки выстрела с учётом всех баффов
FIRE_RATE_UPGRADE_MULT = 0.85  # каждый уровень скорострельности снижает задержку на 15%
ROCKET_SPLASH_RADIUS = 145     # радиус фиолетового сплеша ракеты
ROCKET_PROXIMITY_RADIUS = 60   # бесконтактный подрыв: ракета взрывается рядом с целью, не обязательно попадая прямо

# Турели базы
MAX_TURRETS = 6
TURRET_MIN_RANGE = 0              # бьют даже вплотную к базе — без мёртвой зоны
TURRET_RANGE_SCREEN_FRACTION = 0.5  # радиус наведения — половина ширины текущего экрана (не вся карта)
TURRET_MAX_RANGE = 960            # справочно: половина ширины экрана 1920 (фактический радиус считается от ширины окна)
TURRET_FIRE_INTERVAL_MS = 760       # по астероидам турели стреляют надёжно и сбивают их
TURRET_DAMAGE = 25
TURRET_ASTEROID_MISS_CHANCE = 0.0   # по астероидам попадание гарантированно (100%), астероид уничтожается сразу
TURRET_SHIP_HIT_CHANCE = 0.50       # по вражеским кораблям шанс попадания 50%
TURRET_SHIP_INTERVAL_MS = 900       # по кораблям стреляют осторожнее и реже (было 480)
TURRET_SHIP_DAMAGE = 30
TURRET_TURN_SPEED = 4.6             # быстрый доворот ствола по астероидам (рад/с)
TURRET_SHIP_TURN_SPEED = 1.8        # медленный доворот ствола по кораблям — наведение дольше (рад/с)
TURRET_SHIP_LOCK_MS = 1200          # сколько корабль должен удерживаться в прицеле перед выстрелом (мс)
TURRET_AIM_TOLERANCE = 0.08         # стрельба только когда цель удерживается в прицеле (рад)

# Вражеские лёгкие истребители появляются со 2-й волны и идут до конца уровня
ENEMY_FIRST_WAVE = 2
ENEMY_FIRST_SPAWN_DELAY_MS = 1800   # более быстрый первый влёт истребителей (плотнее бой)
ENEMY_SPAWN_INTERVAL_MS = 4200      # базовый интервал захода истребителей (уменьшен, меньше простоя)
MIN_ENEMY_SPAWN_INTERVAL_MS = 1200
ENEMY_LIGHT_HP = 233                # базовая прочность истребителя (+50% к прежним 155)
ENEMY_LIGHT_HP_PER_WAVE = 11        # прирост прочности истребителя за каждую волну (+50% к прежним 7)
ENEMY_ENTRY_SPEED = 370.0           # скорость подлёта к середине (px/с)
ENEMY_STRAFE_SPEED = 235.0          # базовая скорость маневрирования (px/с)
ENEMY_TURN_SPEED = 3.8              # скорость разворота носа к игроку (рад/с)
ENEMY_FIRE_INTERVAL_MS = 2150
MIN_ENEMY_FIRE_INTERVAL_MS = 1350
ENEMY_CHARGE_MS = 380               # предварительная подсветка орудий перед залпом
ENEMY_BULLET_SPEED = 6.1            # скорость вражеского снаряда (px/кадр)
ENEMY_BULLET_DAMAGE = 12
ENEMY_KILL_CREDITS = 8
ENEMY_BUFF_DROP_CHANCE = 0.12       # шанс выпадения баффа скорострельности с истребителя
FRIGATE_BUFF_DROP_CHANCE = 0.30

# Босс 15-й волны: огромный линкор-дредноут (масштаб 2× фрегата: 256×272 на экране, текстура 512×544)
BOSS_MAX_HP = 13000
BOSS_SPRITE_W, BOSS_SPRITE_H = 256, 272
BOSS_HITBOX_SIZE = (108, 204)       # повёрнутый хитбокс бронекорпуса линкора
BOSS_TARGET_Y_FRAC = 0.49           # высота удержания линкора после влёта (поле и пламя целиком ниже строки статуса)
BOSS_COMBAT_SPEED = 95.0            # медленный грозный манёвр линкора в бою (px/с)
BOSS_TURRET_INTERVAL_MS = 75        # повышенная скорострельность: 6 турелей очередью каждые 75 мс (было 115)
BOSS_TURRET_DAMAGE = 9              # повышенный урон снаряда турели линкора (было 6)
BOSS_TURRET_BULLET_SPEED = 11.5     # повышенная скорость снарядов турелей линкора (было 8.6 px/кадр)
BOSS_TURRET_TURN_SPEED = 18.0       # быстрый точный доворот турелей за маневрирующим игроком (было 14)
BOSS_TURRET_SIZE = 52               # спрайт турели 40×40 увеличен до 52×52 под гигантский корпус
BOSS_DRONE_HP = 1450                # большая прочность каждого из двух дронов-генераторов щита
BOSS_DRONE_RESPAWN_MS = 2000        # через 2 с после гибели обоих дронов линкор выпускает новую пару (было 3 с)
BOSS_DRONE_RADIUS = 22              # радиус попадания по дрону
BOSS_DRONE_OFFSET_X = 94.0          # смещение дронов в стороны перед линкором
BOSS_DRONE_OFFSET_Y = 196.0         # вынос дронов вперёд от носа линкора (перед полем, чтобы их можно было сбить)
BOSS_FIELD_RX = 126                 # радиусы непробиваемого эллиптического поля — точно совпадают со спрайтом 280×340
BOSS_FIELD_RY = 156
BOSS_DRONE_KILL_XP = 20
BOSS_KILL_XP = 400
BOSS_KILL_CREDITS = 150
BOSS_DRONE_KILL_CREDITS = 18
BOSS_CUTSCENE_MS = 5800             # длительность вступительной кат-сцены с обзором линкора
BOSS_CUTSCENE_ZOOM = 1.34           # приближение камеры к линкору во время обзора

# Новая атака линкора: захват цели (метка на игроке + звук наведения), затем рой самонаводящихся ракет
BOSS_HOMING_FIRST_DELAY_MS = 6500       # первый захват через 6.5 с после начала боя с линкором
BOSS_HOMING_INTERVAL_MS = 14000         # пауза между залпами самонаводящихся ракет
BOSS_MISSILE_LOCK_MS = 2300             # длительность наведения/захвата цели до старта пуска ракет
BOSS_HOMING_MISSILE_COUNT = 12          # сколько ракет выпускается за один залп («куча ракет»)
BOSS_HOMING_LAUNCH_BATCH = 2            # сколько ракет вылетает за один такт пуска
BOSS_HOMING_LAUNCH_STEP_MS = 220        # интервал между тактами вылета ракет из шахт
BOSS_HOMING_MISSILE_HP = 20             # прочность ракеты — сбивается выстрелами игрока
BOSS_HOMING_MISSILE_SPEED = 4.4         # скорость ракеты в px/кадр (игрок быстрее — можно уводить)
BOSS_HOMING_MISSILE_TURN_SPEED = 2.5    # скорость доворота ракеты на игрока (рад/с)
BOSS_HOMING_MISSILE_DAMAGE = 14         # урон по игроку от одной ракеты
BOSS_HOMING_MISSILE_LIFE_FRAMES = 1125  # максимальное время жизни ракеты (~15 с) до самоликвидации

# Тяжёлый фрегат противника (начинает появляться с 7-й волны вместе с истребителями)
FRIGATE_FIRST_WAVE = 7
FRIGATE_FIRST_SPAWN_DELAY_MS = 3000
FRIGATE_SPAWN_INTERVAL_MS = 7500
FRIGATE_SHIELD_MAX = 390   # усиленный энергощит фрегата (+50% к прежним 260)
FRIGATE_HP_MAX = 870       # запас прочности корпуса фрегата (+50% к прежним 580; итого 1260 с щитом)
# Ракеты у фрегата пускаются сразу, как только снят его энергощит (а не по 50% корпуса)
FRIGATE_KILL_CREDITS = 20
FRIGATE_TURRET_INTERVAL_MS = 270    # очень скорострельные бортовые турели
FRIGATE_TURRET_BULLET_SPEED = 7.5   # px/кадр
FRIGATE_TURRET_DAMAGE = 5           # ниже урона истребителей (12)
FRIGATE_MISSILE_INTERVAL_MS = 6200
FRIGATE_MISSILE_HP = 35
FRIGATE_MISSILE_SPEED_PX_S = 215.0
FRIGATE_MISSILE_DAMAGE = 50         # урон по базе при попадании ракеты
MISSILE_KILL_CREDITS = 5

# Оперативная группа (улучшение базы и солдаты)
MAX_SQUAD_SOLDIERS = 10
SOLDIER_PATROL_SPEED = 85.0         # px/с по фундаменту базы
SOLDIER_FIRE_INTERVAL_MS = 290      # бодрый огонь автоматического оружия пехоты
SOLDIER_BULLET_DAMAGE = 16
SOLDIER_BULLET_SPEED_MULT = 1.30
SOLDIER_RANGE = 820

# Передышка после магазина перед началом следующей волны
WAVE_REST_MS = 4200

# Экономика валюты, банк и рероллы
CREDITS_PER_KILL = 4           # награда за сбитый астероид
WAVE_BONUS_BASE = 26
WAVE_BONUS_STEP = 4            # базовый бонус за волну: 26 + 4 * номер волны
WAVE_EARLY_BONUS = {1: 44, 2: 26}  # повышенная награда на 1-й и 2-й волнах для быстрого старта билда


def wave_clear_bonus(wave: int) -> int:
    """Бонус кредитов за зачистку волны (на 1-й и 2-й волнах повышен)."""
    return WAVE_BONUS_BASE + WAVE_BONUS_STEP * wave + WAVE_EARLY_BONUS.get(wave, 0)
BANK_DEPOSIT_BONUS = 0.05      # +5% бонус к сумме пополнения общего банка
REROLL_BASE_COST = 30          # первый реролл за уровень стоит 30 кредитов
REROLL_STEP_COST = 50          # каждый следующий реролл до конца уровня дорожает на +50
MAX_REROLLS_PER_WAVE = 2       # не больше 2 рероллов за одну пройденную волну (в одном магазине)

# Цены улучшений: базовая цена + шаг * текущий уровень.
# Самые мощные улучшения (ширина залпа, скорострельность, урон, турели, пехота) стоят заметно дороже.
# Полная зачистка 1-й волны даёт 8*4 + 30 = 62 кредита: хватает только на 1 недорогое улучшение.
UPGRADE_PRICES = {
    "move_speed": (48, 18),
    "bullet_speed": (48, 18),
    "base_hp": (62, 16),
    "squad": (55, 22),              # оперативная группа априори дешевле тяжёлой турели (125)
    "damage": (92, 32),
    "fire_rate": (105, 36),
    "turret": (125, 45),
    "spread": (200, 100),
    "repair": (124, 28),            # ровно в 2 раза дороже базовой «Прочности базы» (62)
}
# Веса появления карт в магазине (обычный вес = 1.0). «Ширина залпа» — мега-редкий дроп с очень малым шансом.
SPREAD_ROLL_WEIGHT = 0.1
UPGRADE_ROLL_WEIGHTS = {
    "spread": SPREAD_ROLL_WEIGHT,
}
BASE_REPAIR_FRACTION = 0.30         # карта «Ремонт базы» лечит 30% максимального HP базы
WEAPON_CARD_PRICES = {"minigun": 150, "rocket": 180}

# Баффы скорострельности
BUFF_SIZE = 32
BUFF_SPEED = 3
BUFF_SPAWN_CHANCE = 750     # реже встречаются на поле (примерно раз в 10 с)
BUFF_DURATION_MS = 40000    # зато каждый подобранный стак действует 40 секунд
MAX_FALLING_BUFFS = 2       # одновременно падает на экран не больше двух бонусов
HEAL_BUFF_AMOUNT = 15               # новый бафф мгновенно лечит корабль игрока на 15 HP
HEAL_BUFF_MAX_PER_WAVE = 2          # максимум 2 баффа лечения выпадает за одну волну
HEAL_BUFF_SPAWN_CHANCE = 700        # шанс самопроизвольного падения лечения с неба (1 из N каждый кадр)
HEAL_BUFF_DROP_CHANCE = 0.06        # дополнительный шанс лечения с уничтоженного истребителя
FRIGATE_HEAL_DROP_CHANCE = 0.18     # дополнительный шанс лечения с уничтоженного фрегата
BASE_SHOOT_DELAY = 400      # базовая задержка между выстрелами (мс)
MIN_SHOOT_DELAY = 35        # минимальная задержка (предел скорострельности)
FIRE_RATE_FACTOR = 0.85     # каждый стак снижает задержку до 85% от предыдущей
