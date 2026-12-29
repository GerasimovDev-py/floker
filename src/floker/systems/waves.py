"""Волновая система: строго фиксированное число астероидов на волну и отдых перед следующей."""

from ..constants import (
    FIRST_SPAWN_DELAY_MS,
    WAVE_BASE_COUNT,
    WAVE_COUNT_STEP,
    WAVE_MISS_ALLOWANCE,
    WAVE_REST_MS,
)
from ..entities.asteroid import Asteroid
from .spawner import spawn_asteroid


class WaveManager:
    """На каждую волну выделяется ровно `total` астероидов.

    Волна завершается только когда все астероиды волны появились и ни одного
    не осталось на поле (все либо сбиты, либо долетели до базы). Затем игра
    открывает магазин на паузе, а после выхода из магазина даёт полноценную
    передышку (WAVE_REST_MS) без единого астероида.
    """

    def __init__(self) -> None:
        self.wave = 1
        self.total = 0
        self.goal = 0
        self.spawned = 0
        self.killed = 0
        self.missed = 0
        self.in_break = False
        self.break_ends_at = 0
        self.next_spawn_at = 0
        self.reset(0)

    @staticmethod
    def _total_for(wave: int) -> int:
        return WAVE_BASE_COUNT + WAVE_COUNT_STEP * wave

    def reset(self, now: int) -> None:
        self.wave = 1
        self._start_wave(now)

    def _prepare_counters(self) -> None:
        self.total = self._total_for(self.wave)
        self.goal = max(1, self.total - WAVE_MISS_ALLOWANCE)
        self.spawned = 0
        self.killed = 0
        self.missed = 0

    def _start_wave(self, now: int) -> None:
        self._prepare_counters()
        self.in_break = False
        self.next_spawn_at = now + FIRST_SPAWN_DELAY_MS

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

    def skip_break(self, now: int) -> None:
        """Совместимость: начинает следующую волну через полноценный отдых."""
        self.start_rest(now)

    def shift_time(self, delta_ms: int) -> None:
        self.next_spawn_at += delta_ms
        self.break_ends_at += delta_ms

    def update(
        self,
        now: int,
        asteroids: list[Asteroid],
        speed: int,
        spawn_interval_ms: int,
    ) -> bool:
        """Обновляет волну. Возвращает True в кадр полного завершения волны."""
        if self.in_break:
            if now >= self.break_ends_at:
                self._start_wave(now)
            return False

        if self.spawned < self.total and now >= self.next_spawn_at:
            spawn_asteroid(asteroids, speed)
            self.spawned += 1
            self.next_spawn_at = now + spawn_interval_ms

        # Полное завершение волны: весь лимит выпущен и ни одного астероида на поле не осталось
        if self.spawned >= self.total and not asteroids:
            self.in_break = True
            self.break_ends_at = now + WAVE_REST_MS
            return True
        return False
