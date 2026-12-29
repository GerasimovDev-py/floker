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

# Сложность: скорость падения астероидов и шанс спавна (1 к N за кадр)
DEFAULT_DIFFICULTY = "normal"
DIFFICULTY_ORDER = ("easy", "normal", "hard")
DIFFICULTIES = {
    "easy": {"label": "Легко", "asteroid_speed": 1, "spawn_interval_ms": 1600},
    "normal": {"label": "Нормально", "asteroid_speed": 1, "spawn_interval_ms": 1250},
    "hard": {"label": "Сложно", "asteroid_speed": 2, "spawn_interval_ms": 950},
}

# Игрок
PLAYER_SPEED = 6
PLAYER_WIDTH = 40
PLAYER_HEIGHT = 40
PLAYER_MAX_HP = 100
PLAYER_HIT_DAMAGE = 20       # урон кораблю от столкновения с астероидом
PLAYER_INVULN_MS = 800       # неуязвимость после удара

# Пули
BULLET_SPEED = 10
BULLET_WIDTH = 6
BULLET_HEIGHT = 15

# Астероиды
ASTEROID_SPEED = 1
ASTEROID_SIZE = 50  # фиксированный размер в пикселях, не зависит от разрешения экрана
# Волны астероидов
WAVE_BASE_COUNT = 6       # астероидов в 1-й волне: WAVE_BASE_COUNT + WAVE_COUNT_STEP * N
WAVE_COUNT_STEP = 2       # прирост астероидов за каждую следующую волну
WAVE_MISS_ALLOWANCE = 3   # сколько астероидов волны можно пропустить, не потеряв шанс её завершить
WAVE_BREAK_MS = 3000      # передышка между волнами (мс)
FIRST_SPAWN_DELAY_MS = 800

# База внизу экрана
BASE_MAX_HP = 100
BASE_DAMAGE = 10        # урон за каждый пропущенный астероид
BASE_HEIGHT = 28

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
TURRET_MIN_RANGE = 150         # не ближе этого расстояния
TURRET_MAX_RANGE = 560         # и не дальше этого расстояния
TURRET_FIRE_INTERVAL_MS = 620

# Передышка после магазина перед началом следующей волны
WAVE_REST_MS = 5000

# Экономика валюты, банк и рероллы
CREDITS_PER_KILL = 4
WAVE_BONUS_BASE = 10
WAVE_BONUS_STEP = 1            # бонус за волну: 10 + номер волны (1-я волна: +11)
BANK_DEPOSIT_BONUS = 0.05      # +5% бонус к сумме пополнения общего банка
REROLL_BASE_COST = 5           # первый реролл в магазине стоит 5 кредитов
REROLL_STEP_COST = 3           # каждый следующий реролл в этом магазине +3

# Цены улучшений: базовая цена + шаг * текущий уровень
# Макс. заработок за 1-ю волну: 8*4 + 11 = 43 кред.; минимум 3 самых дешёвых карт = 13+14+17 = 44!
UPGRADE_PRICES = {
    "move_speed": (13, 5),
    "bullet_speed": (14, 5),
    "base_hp": (17, 6),
    "damage": (18, 6),
    "fire_rate": (20, 7),
    "spread": (26, 10),
    "turret": (32, 16),
}
WEAPON_CARD_PRICES = {"minigun": 38, "rocket": 44}

# Баффы скорострельности
BUFF_SIZE = 32
BUFF_SPEED = 3
BUFF_SPAWN_CHANCE = 300     # шанс 1 к N за кадр
BUFF_DURATION_MS = 5000     # длительность каждого стака
BASE_SHOOT_DELAY = 400      # базовая задержка между выстрелами (мс)
MIN_SHOOT_DELAY = 35        # минимальная задержка (предел скорострельности)
FIRE_RATE_FACTOR = 0.85     # каждый стак снижает задержку до 85% от предыдущей
