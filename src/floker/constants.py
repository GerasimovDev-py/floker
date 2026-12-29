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

# Пули
BULLET_SPEED = 10
BULLET_WIDTH = 6
BULLET_HEIGHT = 15

# Астероиды
ASTEROID_SPEED = 1
ASTEROID_MIN_SIZE = 25
ASTEROID_MAX_SIZE = 25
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

# Баффы скорострельности
BUFF_SIZE = 32
BUFF_SPEED = 3
BUFF_SPAWN_CHANCE = 300     # шанс 1 к N за кадр
BUFF_DURATION_MS = 5000     # длительность каждого стака
BASE_SHOOT_DELAY = 400      # базовая задержка между выстрелами (мс)
MIN_SHOOT_DELAY = 35        # минимальная задержка (предел скорострельности)
FIRE_RATE_FACTOR = 0.85     # каждый стак снижает задержку до 85% от предыдущей
