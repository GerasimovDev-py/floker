"""Волновая система: строго фиксированное число астероидов на волну и отдых перед следующей."""

from ..constants import (
    ENEMY_FIRST_SPAWN_DELAY_MS,
    ENEMY_FIRST_WAVE,
    ENEMY_SPAWN_INTERVAL_MS,
    FIRST_SPAWN_DELAY_MS,
    FRIGATE_FIRST_SPAWN_DELAY_MS,
    FRIGATE_FIRST_WAVE,
    FRIGATE_SPAWN_INTERVAL_MS,
    MAX_WAVE_SPEED_MULT,
    MIN_ENEMY_SPAWN_INTERVAL_MS,
    MIN_SPAWN_INTERVAL_MS,
    WAVE_BASE_COUNT,
    WAVE_COUNT_STEP,
    WAVE_INTERVAL_FACTOR,
    WAVE_MISS_ALLOWANCE,
    WAVE_REST_MS,
    WAVE_SPEED_STEP,
)
from ..entities.asteroid import Asteroid
from .spawner import spawn_asteroid


class WaveManager:
    """На каждую волну выделяется фиксированное число астероидов и вражеских истребителей.

    Волна завершается только когда все астероиды и все истребители этой волны появились
    и на поле не осталось ни астероидов, ни живых вражеских кораблей. Затем игра открывает
    магазин на паузе, а после выхода из магазина даёт передышку (WAVE_REST_MS).
    """

    def __init__(self, level: int = 1) -> None:
        self.level = level
        self.wave = 1
        self.total = 0
        self.goal = 0
        self.spawned = 0
        self.killed = 0
        self.missed = 0
        self.enemy_total = 0
        self.enemies_spawned = 0
        self.next_enemy_spawn_at = 0
        self.frigate_total = 0
        self.frigates_spawned = 0
        self.next_frigate_spawn_at = 0
        self.in_break = False
        self.break_ends_at = 0
        self.next_spawn_at = 0
        self.reset(0, level)

    @staticmethod
    def _total_for(wave: int) -> int:
        return WAVE_BASE_COUNT + WAVE_COUNT_STEP * (wave - 1)

    @property
    def speed_multiplier(self) -> float:
        """Плавное ускорение астероидов с каждой новой волной (с верхним пределом)."""
        return min(MAX_WAVE_SPEED_MULT, 1.0 + WAVE_SPEED_STEP * (self.wave - 1))

    def spawn_interval_for(self, base_interval_ms: float) -> int:
        """Интервал спавна текущей волны: с ростом волны поток становится плотнее."""
        scaled = base_interval_ms * (WAVE_INTERVAL_FACTOR ** max(0, self.wave - 1))
        return max(MIN_SPAWN_INTERVAL_MS, round(scaled))

    @staticmethod
    def enemy_quota(level: int, wave: int) -> int:
        """Число истребителей в волне: с 4-й волны 2, далее +1 каждую волну (до 12)."""
        if level != 1 or wave < ENEMY_FIRST_WAVE:
            return 0
        return min(12, wave - 2)

    @staticmethod
    def frigate_quota(level: int, wave: int) -> int:
        """Число фрегатов: на 1-м уровне с 10-й волны по 1, с 12-й по 2, с 15-й по 3."""
        if level != 1 or wave < FRIGATE_FIRST_WAVE:
            return 0
        if wave < 12:
            return 1
        if wave < 15:
            return 2
        return 3

    def reset(self, now: int, level: int | None = None) -> None:
        if level is not None:
            self.level = level
        self.wave = 1
        self._start_wave(now)

    def _prepare_counters(self) -> None:
        self.total = self._total_for(self.wave)
        self.goal = max(1, self.total - WAVE_MISS_ALLOWANCE)
        self.spawned = 0
        self.killed = 0
        self.missed = 0
        self.enemy_total = self.enemy_quota(self.level, self.wave)
        self.enemies_spawned = 0
        self.frigate_total = self.frigate_quota(self.level, self.wave)
        self.frigates_spawned = 0

    def _start_wave(self, now: int) -> None:
        self._prepare_counters()
        self.in_break = False
        self.next_spawn_at = now + FIRST_SPAWN_DELAY_MS
        self.next_enemy_spawn_at = now + ENEMY_FIRST_SPAWN_DELAY_MS
        self.next_frigate_spawn_at = now + FRIGATE_FIRST_SPAWN_DELAY_MS

    def register_kills(self, count: int = 1) -> None:
        if not self.in_break:
            self.killed += count

    def register_misses(self, count: int = 1) -> None:
        if not self.in_break:
            self.missed += count

    @property
    def resolved(self) -> int:
        """Сколько астероидов волны уже выбыло (сбито или пропущено)."""
        return min(self.total, self.killed + self.missed)

    def start_rest(self, now: int) -> None:
        """Вызывается при выходе из магазина: запускает передышку перед новой волной."""
        self.wave += 1
        self._prepare_counters()
        self.in_break = True
        self.break_ends_at = now + WAVE_REST_MS
        self.next_spawn_at = self.break_ends_at + FIRST_SPAWN_DELAY_MS
        self.next_enemy_spawn_at = self.next_spawn_at + ENEMY_FIRST_SPAWN_DELAY_MS
        self.next_frigate_spawn_at = self.next_spawn_at + FRIGATE_FIRST_SPAWN_DELAY_MS

    def skip_break(self, now: int) -> None:
        """Совместимость: начинает следующую волну через полноценный отдых."""
        self.start_rest(now)

    def shift_time(self, delta_ms: int) -> None:
        self.next_spawn_at += delta_ms
        self.break_ends_at += delta_ms
        if self.next_enemy_spawn_at > 0:
            self.next_enemy_spawn_at += delta_ms
        if self.next_frigate_spawn_at > 0:
            self.next_frigate_spawn_at += delta_ms

    def max_active_fighters(self) -> int:
        """Лимит одновременно маневрирующих в небе истребителей (растёт с волной)."""
        return min(6, 3 + max(0, self.wave - ENEMY_FIRST_WAVE) // 3)

    def fighter_group_size(self) -> int:
        """Истребители влетают звеньями, чтобы на поле видны были именно группы врагов."""
        return 2 if self.wave < 7 else (3 if self.wave < 12 else 4)

    def enemy_group_to_spawn(self, now: int, active_fighters: int = 0, hurry: bool = False) -> int:
        """Выпускает очередное звено истребителей разом. `hurry` убирает пустую паузу на чистом небе."""
        if self.in_break or self.enemies_spawned >= self.enemy_total:
            return 0
        if not hurry and now < self.next_enemy_spawn_at:
            return 0
        free_slots = self.max_active_fighters() - active_fighters
        remaining = self.enemy_total - self.enemies_spawned
        count = max(0, min(free_slots, remaining, self.fighter_group_size()))
        if count <= 0:
            return 0
        self.enemies_spawned += count
        base_interval = round(6500 * (0.94 ** max(0, self.wave - ENEMY_FIRST_WAVE)))
        self.next_enemy_spawn_at = now + max(2800, base_interval)
        return count

    def max_active_frigates(self) -> int:
        return 1 if self.wave < 12 else (2 if self.wave < 15 else 3)

    def should_spawn_enemy(self, now: int, active_fighters: int = 0) -> bool:
        """Проверяет расписание захода истребителей с учётом лимита одновременно активных врагов."""
        if (
            self.in_break
            or self.enemies_spawned >= self.enemy_total
            or active_fighters >= self.max_active_fighters()
            or now < self.next_enemy_spawn_at
        ):
            return False
        self.enemies_spawned += 1
        base = round(ENEMY_SPAWN_INTERVAL_MS * 0.80)
        interval = max(MIN_ENEMY_SPAWN_INTERVAL_MS, round(base * (0.93 ** max(0, self.wave - ENEMY_FIRST_WAVE))))
        self.next_enemy_spawn_at = now + interval
        return True

    def should_spawn_frigate(self, now: int, active_frigates: int = 0) -> bool:
        """Расписание выхода тяжёлых фрегатов (начиная с 10-й волны)."""
        if (
            self.in_break
            or self.frigates_spawned >= self.frigate_total
            or active_frigates >= self.max_active_frigates()
            or now < self.next_frigate_spawn_at
        ):
            return False
        self.frigates_spawned += 1
        self.next_frigate_spawn_at = now + max(9000, FRIGATE_SPAWN_INTERVAL_MS - (self.wave - FRIGATE_FIRST_WAVE) * 300)
        return True

    def enemies_left(self, active_enemies: int) -> int:
        """Сколько истребителей текущей волны ещё осталось (на поле + ещё не влетевшие)."""
        return max(0, self.enemy_total - self.enemies_spawned) + max(0, active_enemies)

    def frigates_left(self, active_frigates: int) -> int:
        return max(0, self.frigate_total - self.frigates_spawned) + max(0, active_frigates)

    def update(
        self,
        now: int,
        asteroids: list[Asteroid],
        speed: float,
        spawn_interval_ms: float,
        active_enemies: int = 0,
        active_missiles: int = 0,
    ) -> bool:
        """Обновляет волну. Возвращает True в кадр полного завершения волны."""
        if self.in_break:
            if now >= self.break_ends_at:
                self._start_wave(now)
            return False

        if self.spawned < self.total and now >= self.next_spawn_at:
            spawn_asteroid(asteroids, speed * self.speed_multiplier)
            self.spawned += 1
            interval = self.spawn_interval_for(spawn_interval_ms)
            self.next_spawn_at = now + interval

        # Полное завершение волны: выпущены все астероиды и истребители, поле очищено от обоих типов врагов.
        # in_break включается в start_rest() после выхода из магазина, когда wave уже увеличен.
        if (
            self.spawned >= self.total
            and not asteroids
            and self.enemies_spawned >= self.enemy_total
            and self.frigates_spawned >= self.frigate_total
            and active_enemies == 0
            and active_missiles == 0
        ):
            return True
        return False
