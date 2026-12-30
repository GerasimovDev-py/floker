"""Волновая система: строго фиксированное число астероидов на волну и отдых перед следующей."""

from ..constants import (
    ASTEROID_MAX_SPEED_FROM_7,
    ASTEROID_SPEED_FROM_WAVE_7,
    ASTEROID_SPEED_STEP_FROM_7,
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
    TOTAL_WAVES,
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
        self.boss_total = 0
        self.boss_spawned = False
        self.in_break = False
        self.break_ends_at = 0
        self.next_spawn_at = 0
        self.reset(0, level)

    @staticmethod
    def _total_for(wave: int) -> int:
        return WAVE_BASE_COUNT + WAVE_COUNT_STEP * (wave - 1)

    @property
    def speed_multiplier(self) -> float:
        """Скорость астероидов: до 7-й волны плавная, с 7-й волны резкий скачок «в разы быстрее»."""
        if self.wave >= 7:
            boosted = ASTEROID_SPEED_FROM_WAVE_7 + ASTEROID_SPEED_STEP_FROM_7 * (self.wave - 7)
            return min(ASTEROID_MAX_SPEED_FROM_7, boosted)
        return min(MAX_WAVE_SPEED_MULT, 1.0 + WAVE_SPEED_STEP * (self.wave - 1))

    def spawn_interval_for(self, base_interval_ms: float) -> int:
        """Интервал спавна текущей волны: с ростом волны поток становится плотнее."""
        scaled = base_interval_ms * (WAVE_INTERVAL_FACTOR ** max(0, self.wave - 1))
        return max(MIN_SPAWN_INTERVAL_MS, round(scaled))

    @staticmethod
    def enemy_quota(level: int, wave: int) -> int:
        """Истребители в волне: со 2-й волны (2 шт.), далее +1 каждую волну (3, 4, ..., 15 на 15-й)."""
        if wave < ENEMY_FIRST_WAVE:
            return 0
        return wave

    @staticmethod
    def frigate_quota(level: int, wave: int) -> int:
        """Фрегаты в волне: с 7-й волны — 1, далее +1 каждые две волны (7–8: 1, 9–10: 2 ... 15: 5).

        Вместе с ростом истребителей (+1 каждую волну) общее число вражеских кораблей в волне
        строго увеличивается на каждой волне: 2, 3, 4, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18, 20.
        """
        if wave < FRIGATE_FIRST_WAVE:
            return 0
        return 1 + (wave - FRIGATE_FIRST_WAVE) // 2

    @staticmethod
    def ships_quota(level: int, wave: int) -> int:
        """Общее число вражеских кораблей (истребители + фрегаты) в заданной волне."""
        return WaveManager.enemy_quota(level, wave) + WaveManager.frigate_quota(level, wave)

    @property
    def is_final_wave(self) -> bool:
        """Является ли текущая волна последней (15-й) волной уровня."""
        return self.wave >= TOTAL_WAVES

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
        self.boss_total = 1 if self.is_final_wave else 0
        self.boss_spawned = False
        if self.boss_total:
            # Волна босса: никаких других противников и даже астероидов — только линкор
            self.total = 0
            self.goal = 0
            self.enemy_total = 0
            self.frigate_total = 0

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
        """Вызывается при выходе из магазина: запускает передышку перед новой волной (не выше 15-й)."""
        if self.wave >= TOTAL_WAVES:
            return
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
        """Лимит одновременно маневрирующих в небе истребителей (плавно растёт с волной до 8)."""
        return min(8, 3 + max(0, self.wave - ENEMY_FIRST_WAVE) // 2)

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
        base_interval = round(3400 * (0.92 ** max(0, self.wave - ENEMY_FIRST_WAVE)))
        self.next_enemy_spawn_at = now + max(1350, base_interval)
        return count

    def max_active_frigates(self) -> int:
        return 1 if self.wave < 9 else (2 if self.wave < 13 else 3)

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
        """Расписание выхода тяжёлых фрегатов (начиная с 7-й волны)."""
        if (
            self.in_break
            or self.frigates_spawned >= self.frigate_total
            or active_frigates >= self.max_active_frigates()
            or now < self.next_frigate_spawn_at
        ):
            return False
        self.frigates_spawned += 1
        self.next_frigate_spawn_at = now + max(3600, FRIGATE_SPAWN_INTERVAL_MS - (self.wave - FRIGATE_FIRST_WAVE) * 320)
        return True

    def enemies_left(self, active_enemies: int) -> int:
        """Сколько истребителей текущей волны ещё осталось (на поле + ещё не влетевшие)."""
        return max(0, self.enemy_total - self.enemies_spawned) + max(0, active_enemies)

    def mark_boss_spawned(self) -> None:
        self.boss_spawned = True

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
        boss_alive: bool = False,
    ) -> bool:
        """Обновляет волну. Возвращает True в кадр полного завершения волны."""
        if self.in_break:
            if now >= self.break_ends_at:
                self._start_wave(now)
            return False

        if not self.is_final_wave and self.spawned < self.total and now >= self.next_spawn_at:
            spawn_asteroid(asteroids, speed * self.speed_multiplier)
            self.spawned += 1
            interval = self.spawn_interval_for(spawn_interval_ms)
            self.next_spawn_at = now + interval

        # Финальная волна с боссом завершается только после появления и гибели линкора (и без других врагов)
        if self.is_final_wave:
            return bool(
                self.boss_spawned and not boss_alive
                and active_enemies == 0 and not asteroids and active_missiles == 0
            )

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
