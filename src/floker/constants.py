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
PLAYER_ACCEL_RESPONSE = 11.5 # плавный набор скорости (лёгкая инерция разгона)
PLAYER_BRAKE_RESPONSE = 6.8  # инерционное скольжение при отпускании клавиш

# Пули
BULLET_SPEED = 10
BULLET_WIDTH = 5
BULLET_HEIGHT = 12

# Астероиды
ASTEROID_SPEED = 1
ASTEROID_SIZE = 50  # фиксированный размер в пикселях, не зависит от разрешения экрана
# Волны астероидов
WAVE_BASE_COUNT = 8       # астероидов в 1-й волне
WAVE_COUNT_STEP = 3       # прирост числа астероидов за каждую следующую волну: 8, 11, 14, 17...
WAVE_SPEED_STEP = 0.06    # +6% к скорости полёта за каждую новую волну
MAX_WAVE_SPEED_MULT = 1.85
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

# Вражеские лёгкие истребители (на 1-м уровне появляются после 3-й волны, начиная с 4-й)
ENEMY_FIRST_WAVE = 4
ENEMY_FIRST_SPAWN_DELAY_MS = 3200   # задержка от старта волны до входа первого истребителя
ENEMY_SPAWN_INTERVAL_MS = 5800      # базовый интервал захода истребителей (быстро ускоряется с волной)
MIN_ENEMY_SPAWN_INTERVAL_MS = 2000
ENEMY_LIGHT_HP = 95                 # повышенная прочность истребителя
ENEMY_LIGHT_HP_PER_WAVE = 4         # основной рост сложности — количество истребителей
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

# Тяжёлый фрегат противника (появляется с 10-й волны 1-го уровня)
FRIGATE_FIRST_WAVE = 10
FRIGATE_FIRST_SPAWN_DELAY_MS = 6200
FRIGATE_SPAWN_INTERVAL_MS = 17000
FRIGATE_SHIELD_MAX = 120
FRIGATE_HP_MAX = 200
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
CREDITS_PER_KILL = 3
WAVE_BONUS_BASE = 8
WAVE_BONUS_STEP = 3            # бонус за волну: 8 + 3 * номер волны (1-я волна: +11)
BANK_DEPOSIT_BONUS = 0.05      # +5% бонус к сумме пополнения общего банка
REROLL_BASE_COST = 10          # первый реролл в магазине стоит 10 кредитов
REROLL_STEP_COST = 7           # каждый следующий реролл в этом магазине +7

# Цены улучшений: базовая цена + шаг * текущий уровень.
# Полная зачистка 1-й волны даёт максимум 8*3 + 11 = 35 кредитов — этого хватает
# только на одно базовое улучшение (самые дешёвые две карты стоят 28 + 30 = 58).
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
