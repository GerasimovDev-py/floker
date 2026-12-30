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

# Астероиды
ASTEROID_SPEED = 1
ASTEROID_SIZE = 50  # фиксированный размер в пикселях, не зависит от разрешения экрана
# Структура кампании и волн
TOTAL_WAVES = 15          # уровень (планета) состоит из 15 волн — после 15-й уровень пройден
TOTAL_LEVELS = 10         # число планет-уровней на галактической карте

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
WEAPON_BASE_DAMAGE = {"cannon": 20, "minigun": 8, "rocket": 110}
MIN_WEAPON_DELAY = 24          # абсолютный предел задержки выстрела с учётом всех баффов
FIRE_RATE_UPGRADE_MULT = 0.85  # каждый уровень скорострельности снижает задержку на 15%
ROCKET_SPLASH_RADIUS = 145     # радиус фиолетового сплеша ракеты

# Турели базы
MAX_TURRETS = 6
TURRET_MIN_RANGE = 45          # не ближе этого расстояния от ствольной коробки
TURRET_MAX_RANGE = 680         # и не дальше этого расстояния
TURRET_FIRE_INTERVAL_MS = 760       # по астероидам турели стреляют надёжно и сбивают их
TURRET_DAMAGE = 25
TURRET_ASTEROID_MISS_CHANCE = 0.0   # по астероидам попадание гарантированно (100%)
TURRET_SHIP_HIT_CHANCE = 0.50       # по вражеским кораблям шанс попадания 50%
TURRET_SHIP_INTERVAL_MS = 480
TURRET_SHIP_DAMAGE = 30
TURRET_TURN_SPEED = 4.6        # скорость доворота ствола (рад/с)
TURRET_AIM_TOLERANCE = 0.08    # стрельба только когда цель удерживается в прицеле (рад)

# Вражеские лёгкие истребители появляются со 2-й волны и идут до конца уровня
ENEMY_FIRST_WAVE = 2
ENEMY_FIRST_SPAWN_DELAY_MS = 1800   # более быстрый первый влёт истребителей (плотнее бой)
ENEMY_SPAWN_INTERVAL_MS = 4200      # базовый интервал захода истребителей (уменьшен, меньше простоя)
MIN_ENEMY_SPAWN_INTERVAL_MS = 1200
ENEMY_LIGHT_HP = 155                # увеличенная базовая прочность истребителя
ENEMY_LIGHT_HP_PER_WAVE = 7         # прирост прочности истребителя за каждую волну
ENEMY_ENTRY_SPEED = 370.0           # скорость подлёта к середине (px/с)
ENEMY_STRAFE_SPEED = 235.0          # базовая скорость маневрирования (px/с)
ENEMY_TURN_SPEED = 3.8              # скорость разворота носа к игроку (рад/с)
ENEMY_FIRE_INTERVAL_MS = 2150
MIN_ENEMY_FIRE_INTERVAL_MS = 1350
ENEMY_CHARGE_MS = 380               # предварительная подсветка орудий перед залпом
ENEMY_BULLET_SPEED = 6.1            # скорость вражеского снаряда (px/кадр)
ENEMY_BULLET_DAMAGE = 12
ENEMY_KILL_CREDITS = 12
ENEMY_BUFF_DROP_CHANCE = 0.12       # баффов стало меньше, но каждый живёт дольше
FRIGATE_BUFF_DROP_CHANCE = 0.30

# Босс 15-й волны: огромный линкор-дредноут (масштаб 2× фрегата: 256×272 на экране, текстура 512×544)
BOSS_MAX_HP = 13000
BOSS_SPRITE_W, BOSS_SPRITE_H = 256, 272
BOSS_HITBOX_SIZE = (108, 204)       # повёрнутый хитбокс бронекорпуса линкора
BOSS_TARGET_Y_FRAC = 0.49           # высота удержания линкора после влёта (поле и пламя целиком ниже строки статуса)
BOSS_COMBAT_SPEED = 95.0            # медленный грозный манёвр линкора в бою (px/с)
BOSS_TURRET_INTERVAL_MS = 115       # 6 турелей стреляют очень быстро по очереди (каждые 115 мс следующая)
BOSS_TURRET_DAMAGE = 6
BOSS_TURRET_BULLET_SPEED = 8.6      # быстрые снаряды турелей линкора — сложнее уворачиваться
BOSS_TURRET_TURN_SPEED = 14.0       # резкий доворот турелей за маневрирующим игроком
BOSS_TURRET_SIZE = 52               # спрайт турели 40×40 увеличен до 52×52 под гигантский корпус
BOSS_DRONE_HP = 1450                # большая прочность каждого из двух дронов-генераторов щита
BOSS_DRONE_RESPAWN_MS = 3000        # всего через 3 с после гибели обоих дронов линкор выпускает новую пару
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

# Тяжёлый фрегат противника (начинает появляться с 7-й волны вместе с истребителями)
FRIGATE_FIRST_WAVE = 7
FRIGATE_FIRST_SPAWN_DELAY_MS = 3000
FRIGATE_SPAWN_INTERVAL_MS = 7500
FRIGATE_SHIELD_MAX = 260   # усиленный энергощит фрегата
FRIGATE_HP_MAX = 580       # увеличенный запас прочности корпуса фрегата (итого 840 HP с щитом)
# Ракеты у фрегата пускаются сразу, как только снят его энергощит (а не по 50% корпуса)
FRIGATE_KILL_CREDITS = 30
FRIGATE_TURRET_INTERVAL_MS = 270    # очень скорострельные бортовые турели
FRIGATE_TURRET_BULLET_SPEED = 7.5   # px/кадр
FRIGATE_TURRET_DAMAGE = 5           # ниже урона истребителей (12)
FRIGATE_MISSILE_INTERVAL_MS = 6200
FRIGATE_MISSILE_HP = 35
FRIGATE_MISSILE_SPEED_PX_S = 215.0
FRIGATE_MISSILE_DAMAGE = 50         # урон по базе при попадании ракеты
MISSILE_KILL_CREDITS = 8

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
CREDITS_PER_KILL = 6           # награда за сбитый астероид (было 3 — ранний экономический голод)
WAVE_BONUS_BASE = 35
WAVE_BONUS_STEP = 5            # бонус за волну: 35 + 5 * номер волны (1-я волна: +40)
BANK_DEPOSIT_BONUS = 0.05      # +5% бонус к сумме пополнения общего банка
REROLL_BASE_COST = 10          # первый реролл в магазине стоит 10 кредитов
REROLL_STEP_COST = 7           # каждый следующий реролл в этом магазине +7

# Цены улучшений: базовая цена + шаг * текущий уровень.
# Полная зачистка 1-й волны даёт 8*6 + 40 = 88 кредитов: хватает на 1–2 полноценных улучшения,
# причём из любых трёх выпавших карт минимум две доступны для покупки сразу.
UPGRADE_PRICES = {
    "move_speed": (28, 11),
    "bullet_speed": (30, 11),
    "base_hp": (38, 13),
    "damage": (44, 15),
    "fire_rate": (46, 16),
    "spread": (68, 24),
    "turret": (62, 28),
    "squad": (34, 12),
    "repair": (76, 12),             # ровно в 2 раза дороже базовой «Прочности базы» (38)
}
BASE_REPAIR_FRACTION = 0.30         # карта «Ремонт базы» лечит 30% максимального HP базы
WEAPON_CARD_PRICES = {"minigun": 78, "rocket": 96}

# Баффы скорострельности
BUFF_SIZE = 32
BUFF_SPEED = 3
BUFF_SPAWN_CHANCE = 750     # реже встречаются на поле (примерно раз в 10 с)
BUFF_DURATION_MS = 40000    # зато каждый подобранный стак действует 40 секунд
MAX_FALLING_BUFFS = 2       # одновременно падает на экран не больше двух бонусов
BASE_SHOOT_DELAY = 400      # базовая задержка между выстрелами (мс)
MIN_SHOOT_DELAY = 35        # минимальная задержка (предел скорострельности)
FIRE_RATE_FACTOR = 0.85     # каждый стак снижает задержку до 85% от предыдущей
