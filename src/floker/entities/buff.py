"""Падающие баффы и логика стака скорострельности."""

import math

import pygame

from ..constants import (
    BASE_SHOOT_DELAY,
    BUFF_DURATION_MS,
    BUFF_SIZE,
    BUFF_SPEED,
    FIRE_RATE_FACTOR,
    MIN_SHOOT_DELAY,
)
from ..sprites import get_buff_glow, get_buff_sprite, get_heal_buff_glow, get_heal_buff_sprite
from ..textures import blit_anim_frame


class Buff:
    """Падающий бонус на экране: `kind="fire_rate"` — скорострельность, `kind="heal"` — лечение +15 HP."""

    def __init__(self, x: int, y: float | None = None, kind: str = "fire_rate") -> None:
        self.kind = kind
        self.rect = pygame.Rect(x, round(-BUFF_SIZE if y is None else y), BUFF_SIZE, BUFF_SIZE)
        self.y = float(self.rect.y)

    def update(self) -> None:
        self.y += BUFF_SPEED
        self.rect.y = round(self.y)

    def is_offscreen(self, screen_height: int) -> bool:
        return self.rect.top > screen_height

    def draw(self, surface: pygame.Surface) -> None:
        now = pygame.time.get_ticks()
        if self.kind == "heal":
            pulse = 1.0 + 0.16 * math.sin(now * 0.009)
            glow_size = round(74 * pulse)
            glow = pygame.transform.smoothscale(get_heal_buff_glow(), (glow_size, glow_size))
            surface.blit(glow, glow.get_rect(center=self.rect.center), special_flags=pygame.BLEND_RGB_ADD)
            ring_r = round(22 + 3 * math.sin(now * 0.009))
            pygame.draw.circle(surface, (75, 230, 125), self.rect.center, max(12, ring_r), width=2)
            badge = get_heal_buff_sprite()
            surface.blit(badge, badge.get_rect(center=self.rect.center))
            return
        if not blit_anim_frame(surface, "buff_pulse", now // 60, self.rect.center, additive=True):
            pulse = 1.0 + 0.14 * math.sin(now * 0.007)
            glow_size = round(72 * pulse)
            glow = pygame.transform.smoothscale(get_buff_glow(), (glow_size, glow_size))
            surface.blit(glow, glow.get_rect(center=self.rect.center), special_flags=pygame.BLEND_RGB_ADD)
        badge = get_buff_sprite()
        surface.blit(badge, badge.get_rect(center=self.rect.center))


class FireRateBuff:
    """Стакающийся бафф скорострельности.

    Каждый подобранный бонус добавляет отдельный стак со своим таймером жизни.
    Чем больше активных стаков, тем меньше задержка между выстрелами.
    """

    def __init__(self) -> None:
        self._expires_at: list[int] = []

    def add_stack(self, now: int) -> None:
        self._expires_at.append(now + BUFF_DURATION_MS)

    def update(self, now: int) -> None:
        self._expires_at = [exp for exp in self._expires_at if exp > now]

    def shift_time(self, delta_ms: int) -> None:
        """Сдвигает таймеры стаков (чтобы время паузы их не сжигало)."""
        self._expires_at = [exp + delta_ms for exp in self._expires_at]

    @property
    def stacks(self) -> int:
        return len(self._expires_at)

    @property
    def factor(self) -> float:
        """Множитель скорострельности от временных стаков (для суммирования с билдом)."""
        return FIRE_RATE_FACTOR ** self.stacks

    @property
    def shoot_delay(self) -> int:
        """Текущая задержка между выстрелами с учётом всех стаков."""
        delay = BASE_SHOOT_DELAY * self.factor
        return max(MIN_SHOOT_DELAY, round(delay))
