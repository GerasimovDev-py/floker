"""Волновая система появления астероидов."""

from ..constants import (
    FIRST_SPAWN_DELAY_MS,
    WAVE_BASE_COUNT,
    WAVE_BREAK_MS,
    WAVE_COUNT_STEP,
    WAVE_MISS_ALLOWANCE,
)
from ..entities.asteroid import Asteroid
from .spawner import spawn_asteroid


class WaveManager:
    """Управляет волнами: лимитом астероидов, целью убийств и передышкой между волнами."""

    def __init__(self) -> None:
        self.wave = 1
        self.total = 0
        self.goal = 0
        self.spawned = 0
        self.killed = 0
        self.in_break = False
        self.break_ends_at = 0
        self.next_spawn_at = 0
        self.reset(0)

    def reset(self, now: int) -> None:
        self.wave = 1
        self._start_wave(now)

    @staticmethod
    def _total_for(wave: int) -> int:
        return WAVE_BASE_COUNT + WAVE_COUNT_STEP * wave

    def _start_wave(self, now: int) -> None:
        self.total = self._total_for(self.wave)
        self.goal = max(1, self.total - WAVE_MISS_ALLOWANCE)
        self.spawned = 0
        self.killed = 0
        self.in_break = False
        self.next_spawn_at = now + FIRST_SPAWN_DELAY_MS

    def register_kills(self, count: int = 1) -> None:
        if not self.in_break:
            self.killed += count

    def shift_time(self, delta_ms: int) -> None:
        """Сдвигает таймеры волн на время паузы."""
        self.next_spawn_at += delta_ms
        self.break_ends_at += delta_ms

    def update(
        self,
        now: int,
        asteroids: list[Asteroid],
        speed: int,
        spawn_interval_ms: int,
    ) -> None:
        if self.in_break:
            if now >= self.break_ends_at:
                self.wave += 1
                self._start_wave(now)
            return

        # Спавним не больше выделенного на волну количества астероидов
        if self.spawned < self.total and now >= self.next_spawn_at:
            spawn_asteroid(asteroids, speed)
            self.spawned += 1
            self.next_spawn_at = now + spawn_interval_ms

        # Волна пройдена, если набрано нужное число убийств
        # Либо весь запас волны выпущен и на экране не осталось астероидов (защита от зависания)
        kills_reached = self.killed >= self.goal
        wave_exhausted = self.spawned >= self.total and not asteroids
        if kills_reached or wave_exhausted:
            self.in_break = True
            self.break_ends_at = now + WAVE_BREAK_MS
