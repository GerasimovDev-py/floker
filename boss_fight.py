"""Отдельный запуск сразу последней (15-й) волны и файта с боссом «Линкор-дредноут».

Запуск из корня проекта:
    .venv\\Scripts\\python.exe boss_fight.py
    python boss_fight.py
    (или двойной клик по boss_fight.bat)

Полезные флаги:
    --planet N           номер планеты (1..10), на которую записывается победа во временном профиле (по умолч. 1)
    --weapon minigun|rocket|cannon   оружие для босс-файта (по умолч. minigun)
    --skip-cutscene      начать сразу с боя, без вступительной обзорной кат-сцены
    --no-gear            дать только стандартную пушку и базу без подготовленного снаряжения 15-й волны

Горячие клавиши во время файта:
    WASD / стрелки — движение, ЛКМ или Пробел — огонь, Shift — рывок
    F5 — мгновенно перезапустить файт с боссом (не закрывая окно)
    Пробел / ЛКМ / Esc во время кат-сцены — пропустить обзор

Основной файл сохранения `src/floker_save.json` НЕ изменяется: лаунчер работает с временной
копией профиля, поэтому победа или поражение над боссом не влияют на ваш основной прогресс.
"""

from __future__ import annotations

import argparse
import atexit
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

# Корректная кириллица в консоли Windows при запуске и через .bat, и напрямую
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass

import pygame

from floker.constants import (
    BASE_HP_UPGRADE_AMOUNT,
    BOSS_DRONE_HP,
    BOSS_DRONE_RESPAWN_MS,
    FPS,
    MAX_SQUAD_SOLDIERS,
    MAX_TURRETS,
    TOTAL_LEVELS,
    TOTAL_WAVES,
)
from floker.entities import Turret
from floker.game import PLAYING, Game
from floker.ui.fonts import draw_text

# Снаряжение, примерно соответствующее к 15-й волне кампании (чтобы линкор с 13000 HP и дронами
# с 950 HP было реально интересно проходить, а не полировать его базовой пушкой полчаса).
BOSS_LOADOUT_LEVELS = {
    "damage": 6,
    "fire_rate": 5,
    "spread": 2,
    "bullet_speed": 2,
    "move_speed": 2,
    "base_hp": 4,
}
BOSS_LOADOUT_TURRETS = 4
BOSS_LOADOUT_SQUAD = 5


class BossSandboxGame(Game):
    """Игра, сразу стартующая в финальной волне с боссом и умеющая перезапускать его по F5."""

    def __init__(
        self,
        *,
        save_path: Path | None = None,
        planet: int = 1,
        weapon: str = "minigun",
        gear: bool = True,
        skip_cutscene: bool = False,
    ) -> None:
        self.planet = max(1, min(TOTAL_LEVELS, planet))
        self.weapon = weapon
        self.gear = gear
        self.skip_cutscene = skip_cutscene
        self._f5_prev = False
        super().__init__(save_path=save_path)
        pygame.display.set_caption("Floker — Финальный босс: Линкор-дредноут (15-я волна)")

    def restart_boss(self) -> None:
        """Сбрасывает поле и мгновенно поднимает 15-ю волну с выходом линкора-дредноута."""
        self._start_game(level=self.planet)
        now = pygame.time.get_ticks()
        sw, sh = self.screen.get_size()

        if self.gear:
            for key, lvl in BOSS_LOADOUT_LEVELS.items():
                self.build.add_level(key, lvl)
            self.base.max_hp += self.build.max_base_hp_bonus()
            self.base.hp = self.base.max_hp
            n_turrets = min(BOSS_LOADOUT_TURRETS, MAX_TURRETS)
            for i in range(n_turrets):
                self.turrets.append(Turret(len(self.turrets)))
            self.build.levels["turret"] = len(self.turrets)
            self.build.add_level("squad", min(BOSS_LOADOUT_SQUAD, MAX_SQUAD_SOLDIERS))
            if self.weapon in ("minigun", "rocket"):
                self.build.select_weapon(self.weapon)
            self._sync_soldiers()
            self.player.speed = self.build.move_speed * self.player.station_speed_mult

        # Ставим корабль в центр над палубой базы и синхронизируем инерционные координаты
        self.base.sync_screen(sw, sh)
        self.player.rect.center = (sw // 2, max(160, self.base.deck_top - 100))
        self.player._fx = float(self.player.rect.x)
        self.player._fy = float(self.player.rect.y)
        self.player._last_rect_pos = (self.player.rect.x, self.player.rect.y)
        self.player.vx = self.player.vy = 0.0

        # Перепрыгиваем сразу на 15-ю волну: без астероидов, истребителей и фрегатов, сразу босс
        self.waves.wave = TOTAL_WAVES
        self.waves._start_wave(now)
        self.asteroids.clear()
        self.enemies.clear()
        self.enemy_bullets.clear()
        self.missiles.clear()

        # Один кадр штатного обновления запускает кат-сцену и спавн линкора
        self._update()
        if self.skip_cutscene and self.boss is not None:
            self._finish_cutscene(now)

    def run(self) -> None:
        self.restart_boss()
        try:
            while self.running:
                self.clock.tick(FPS)
                self._handle_events()
                keys = pygame.key.get_pressed()
                f5_now = bool(keys[pygame.K_F5])
                if f5_now and not self._f5_prev:
                    self.restart_boss()
                self._f5_prev = f5_now
                if self.state == PLAYING:
                    self._update()
                self._draw()
        finally:
            self.audio.pause_music()
            pygame.quit()

    def _draw(self) -> None:
        super()._draw()
        # Маленькая ненавязчивая подсказка поверх уже отрисованного кадра
        w, h = self.screen.get_size()
        hint = "F5 — перезапуск босса"
        surf = pygame.Surface((218, 24), pygame.SRCALPHA)
        pygame.draw.rect(surf, (8, 14, 26, 165), surf.get_rect(), border_radius=7)
        self.screen.blit(surf, (w - surf.get_width() - 10, h - surf.get_height() - 8))
        draw_text(self.screen, hint, (w - 119, h - 20), 13, (200, 218, 244), bold=True, anchor="center", shadow=False)
        pygame.display.flip()


def _make_sandbox_save_path() -> Path:
    """Временная копия основного профиля: сохраняет прокачку станции, но не трогает реальный сейв."""
    tmp_dir = Path(tempfile.mkdtemp(prefix="floker_boss_"))
    atexit.register(shutil.rmtree, tmp_dir, ignore_errors=True)
    dst = tmp_dir / "save.json"
    real_save = SRC_DIR / "floker_save.json"
    if real_save.exists():
        try:
            shutil.copy2(real_save, dst)
        except OSError:
            pass
    return dst


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Мгновенный запуск 15-й волны и боя с линкором-дредноутом.")
    parser.add_argument("--planet", type=int, default=1, help=f"Планета 1..{TOTAL_LEVELS} (по умолч. 1)")
    parser.add_argument("--weapon", choices=("minigun", "rocket", "cannon"), default="minigun",
                        help="Оружие для боя (по умолч. minigun)")
    parser.add_argument("--skip-cutscene", action="store_true", help="Сразу начать бой без вступительного обзора")
    parser.add_argument("--no-gear", action="store_true", help="Без стартового снаряжения 15-й волны (чистая база)")
    args = parser.parse_args(argv)

    print("=" * 64)
    print("FLOKER • ЗАПУСК ФИНАЛЬНОЙ 15-Й ВОЛНЫ И ФАЙТА С ЛИНКОРОМ-ДРЕДНОУТОМ")
    print("=" * 64)
    print(f"Планета: {max(1, min(TOTAL_LEVELS, args.planet))}  •  Оружие: {args.weapon}  •  "
          f"Снаряжение 15-й волны: {'нет' if args.no_gear else 'да'}  •  "
          f"Кат-сцена: {'пропуск' if args.skip_cutscene else 'с обзором'}")
    print("Управление: WASD — движение, ЛКМ/Пробел — огонь, Shift — рывок, F5 — перезапуск босса.")
    print(f"Цель: сбить ОБА дронов генераторов (по {BOSS_DRONE_HP} HP), чтобы снять поле. "
          f"Новые дроны вылетают каждые {BOSS_DRONE_RESPAWN_MS / 1000.0:.0f} с.")
    print("Прогресс вашего основного сохранения (src/floker_save.json) НЕ затрагивается.\n")

    game = BossSandboxGame(
        save_path=_make_sandbox_save_path(),
        planet=args.planet,
        weapon=args.weapon,
        gear=not args.no_gear,
        skip_cutscene=args.skip_cutscene,
    )
    game.run()


if __name__ == "__main__":
    main()
