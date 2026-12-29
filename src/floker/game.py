"""Основной игровой цикл, состояния меню/карты/магазина и координация сущностей."""

import math

import pygame

from .audio import SoundManager
from .constants import (
    BANK_DEPOSIT_BONUS,
    CREDITS_PER_KILL,
    DIFFICULTIES,
    FPS,
    HEIGHT,
    MAX_TURRETS,
    PLAYER_HIT_DAMAGE,
    RESOLUTIONS,
    TITLE,
    TURRET_MAX_RANGE,
    TURRET_MIN_RANGE,
    WAVE_BONUS_BASE,
    WAVE_BONUS_STEP,
    WIDTH,
)
from .entities import Asteroid, Base, Buff, Bullet, FireRateBuff, Player, Turret
from .systems import (
    BankStorage,
    ParticleSystem,
    PlayerBuild,
    WaveManager,
    collect_buffs,
    get_upgrade_cost,
    handle_bullet_hits,
    reroll_upgrades,
    roll_upgrades,
    spawn_buffs,
)
from .ui import GalaxyMap, Hud, Menu, SpaceBackground, UpgradeShopUI

MENU = "menu"
GALAXY_MAP = "galaxy_map"
PLAYING = "playing"
PAUSED = "paused"
UPGRADE = "upgrade"
GAME_OVER = "game_over"


class Game:
    def __init__(self) -> None:
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()

        self.space_bg = SpaceBackground()
        self.hud = Hud()
        self.audio = SoundManager()
        self.menu = Menu(on_ui_sound=self.audio.play_ui_click)
        self.galaxy_map = GalaxyMap()
        self.shop = UpgradeShopUI()

        self.bank_storage = BankStorage()

        self.state = MENU
        self.current_level = 1
        self.build = PlayerBuild()
        self.turrets: list[Turret] = []

        self.player = Player()
        self.bullets: list[Bullet] = []
        self.asteroids: list[Asteroid] = []
        self.buffs: list[Buff] = []
        self.fire_rate_buff = FireRateBuff()
        self.base = Base()
        self.waves = WaveManager()
        self.fx = ParticleSystem()

        self.credits = 0
        self.score = 0
        self.last_shot = 0
        self.paused_at = 0
        self.shop_note = ""
        self.running = True

        self.audio.set_sfx_volume(self.menu.sfx_volume / 100)
        self.audio.set_music_volume(self.menu.music_volume / 100)
        self.audio.start_menu_music()

    def run(self) -> None:
        while self.running:
            self.clock.tick(FPS)
            self._handle_events()
            if self.state == PLAYING:
                self._update()
            self._draw()
        pygame.quit()

    def _start_game(self, level: int = 1) -> None:
        self.current_level = level
        self.build = PlayerBuild()
        self.turrets.clear()
        self.bullets.clear()
        self.asteroids.clear()
        self.buffs.clear()
        self.fx.clear()
        self.fire_rate_buff = FireRateBuff()
        self.base = Base()
        self.player = Player()
        self.player.speed = self.build.move_speed
        now = pygame.time.get_ticks()
        self.waves.reset(now)
        self.credits = 0
        self.score = 0
        self.last_shot = now - self.build.shoot_delay()
        self.state = PLAYING
        self.audio.pause_music()

    def _open_galaxy_map(self) -> None:
        self.state = GALAXY_MAP
        self.audio.start_menu_music()

    def _pause_game(self) -> None:
        self.paused_at = pygame.time.get_ticks()
        self.state = PAUSED
        self.menu.open_pause()
        self.audio.start_menu_music()

    def _resume_game(self) -> None:
        now = pygame.time.get_ticks()
        delta = now - self.paused_at
        self.fire_rate_buff.shift_time(delta)
        self.waves.shift_time(delta)
        self.last_shot += delta
        self.player.invuln_until += delta
        self.state = PLAYING
        self.audio.pause_music()

    def _go_to_main_menu(self) -> None:
        self.state = MENU
        self.menu.open_main()
        self.audio.start_menu_music()

    def _open_upgrade_shop(self, now: int) -> None:
        wave_num = self.waves.wave
        bonus = WAVE_BONUS_BASE + WAVE_BONUS_STEP * wave_num
        self.credits += bonus
        self.score += bonus
        # Полная зачистка неба перед отдыхом (гарантия WaveManager, подстрахуемся тут)
        self.asteroids.clear()
        choices = roll_upgrades(self.build, 3)
        self.shop.open(wave_num, choices)
        self.shop_note = f"Начислен бонус за волну: +{bonus} кредитов. После магазина — отдых!"
        self.state = UPGRADE
        self.audio.start_menu_music()

    def _reroll_shop(self) -> None:
        cost = self.shop.reroll_cost
        if self.credits < cost:
            self.shop_note = f"Недостаточно кредитов для реролла! Нужно {cost}, у вас {self.credits}."
            self.audio.play_ui_click()
            return
        self.credits -= cost
        fresh = reroll_upgrades(self.build, self.shop.choices, 3)
        self.shop.replace_choices(fresh)
        self.shop_note = f"Карты обновлены за {cost} кред. Следующий реролл: {self.shop.reroll_cost} кред."
        self.audio.play_ui_click()

    def _buy_shop_item(self, index: int) -> None:
        if index < 0 or index >= len(self.shop.choices):
            return
        key = self.shop.choices[index]
        if key in self.shop.bought:
            self.shop_note = "Это улучшение уже куплено в этой карточке (можно сделать реролл!)."
            self.audio.play_ui_click()
            return
        cost = get_upgrade_cost(key, self.build)
        if self.credits < cost:
            self.shop_note = f"Недостаточно кредитов! Нужно {cost}, у вас {self.credits}."
            self.audio.play_ui_click()
            return

        self.credits -= cost
        if key == "base_hp":
            self.build.add_level("base_hp")
            self.base.max_hp += 25
            self.base.hp = min(self.base.max_hp, self.base.hp + 25)
        elif key == "turret":
            if len(self.turrets) < MAX_TURRETS:
                self.turrets.append(Turret(len(self.turrets)))
                self.build.levels["turret"] = len(self.turrets)
        elif key in ("minigun", "rocket"):
            self.build.weapon = key
        else:
            self.build.add_level(key)

        self.shop.mark_bought(index)
        self.shop_note = f"Улучшение применено! Осталось кредитов: {self.credits}."
        self.audio.play_ui_click()

    def _save_to_bank(self) -> None:
        amount = self.credits
        if amount <= 0:
            self.shop_note = "Нет свободных кредитов для перевода в банк."
            self.audio.play_ui_click()
            return
        bonus = max(1, round(amount * BANK_DEPOSIT_BONUS))
        total = amount + bonus
        self.bank_storage.deposit(total)
        self.credits = 0
        self.shop_note = f"В банк зачислено {amount} + {bonus} (+5% бонус) = +{total}! Баланс: {self.bank_storage.bank}."
        self.audio.play_buff()

    def _close_shop_next_wave(self) -> None:
        now = pygame.time.get_ticks()
        self.asteroids.clear()  # убеждаемся, что со старой волны не осталось ни одного астероида
        self.waves.start_rest(now)  # полноценный отдых WAVE_REST_MS до спавна новой волны
        self.state = PLAYING
        self.last_shot = now
        self.shop_note = ""
        self.audio.pause_music()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                continue

            if self.state == PLAYING:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self._pause_game()
                continue

            if self.state == GALAXY_MAP:
                action = self.galaxy_map.handle_event(event)
                if action == "start_level_1":
                    self._start_game(1)
                elif action == "back":
                    self._go_to_main_menu()
                continue

            if self.state == UPGRADE:
                action = self.shop.handle_event(event, *self.screen.get_size())
                if action and action.startswith("buy:"):
                    self._buy_shop_item(int(action.split(":")[1]))
                elif action == "bank":
                    self._save_to_bank()
                elif action == "reroll":
                    self._reroll_shop()
                elif action == "next":
                    self._close_shop_next_wave()
                continue

            action = self.menu.handle_event(event)
            if action == "start":
                self._open_galaxy_map()
            elif action == "restart":
                self._start_game(self.current_level)
            elif action == "resume":
                self._resume_game()
            elif action == "main_menu":
                self._go_to_main_menu()
            elif action == "resolution_changed":
                self._apply_resolution()
            elif action == "sfx_volume_changed":
                self.audio.set_sfx_volume(self.menu.sfx_volume / 100)
                self.audio.play_shoot()
            elif action == "music_volume_changed":
                self.audio.set_music_volume(self.menu.music_volume / 100)
            elif action == "quit":
                self.running = False

    def _apply_resolution(self) -> None:
        size = RESOLUTIONS[self.menu.resolution_index]
        self.screen = pygame.display.set_mode(size)
        self.base.sync_screen(*size)

    def _fire_weapon(self, now: int, target: tuple[int, int]) -> None:
        delay = self.build.shoot_delay(self.fire_rate_buff.stacks)
        if now - self.last_shot <= delay:
            return

        is_rocket = self.build.weapon == "rocket"
        count = self.build.projectile_count
        base_ang = math.atan2(target[1] - self.player.rect.centery, target[0] - self.player.rect.centerx)
        step_ang = math.radians(9 if is_rocket else 6.5)
        start_x, start_y = self.player.rect.center

        for i in range(count):
            offset_idx = i - (count - 1) / 2
            ang = base_ang + offset_idx * step_ang
            direction = (math.cos(ang), math.sin(ang))
            self.bullets.append(
                Bullet(
                    start_x, start_y, direction,
                    damage=self.build.base_damage,
                    speed_mult=self.build.bullet_speed_mult,
                    is_rocket=is_rocket,
                    splash_radius=self.build.splash_radius,
                )
            )

        self.last_shot = now
        if self.build.weapon == "minigun":
            self.audio.play_machinegun(delay)
        elif is_rocket:
            self.audio.play_rocket()
        else:
            self.audio.play_shoot(delay)

    def _update_turrets(self, now: int) -> list[tuple[int, int, int]]:
        """Возвращает список сбитых турелями астероидов (x, y, size)."""
        if not self.turrets:
            return []
        sw, _ = self.screen.get_size()
        base_top = self.base.rect.top
        killed_spots: list[tuple[int, int, int]] = []

        for i, turret in enumerate(self.turrets):
            tx = round((i + 1) / (len(self.turrets) + 1) * sw)
            ty = base_top - 8

            best: Asteroid | None = None
            best_y = -10**9
            for a in self.asteroids:
                dist = math.hypot(a.rect.centerx - tx, a.rect.centery - ty)
                if TURRET_MIN_RANGE <= dist <= TURRET_MAX_RANGE and a.rect.centery > best_y:
                    best_y = a.rect.centery
                    best = a

            if best is not None:
                turret.angle = math.atan2(best.rect.centery - ty, best.rect.centerx - tx)
                if now - turret.last_shot >= turret.interval:
                    turret.last_shot = now
                    turret.beam_end = best.rect.center
                    turret.beam_until = now + 110
                    if best in self.asteroids:
                        self.asteroids.remove(best)
                        killed_spots.append((best.rect.centerx, best.rect.centery, best.rect.width))
        return killed_spots

    def _update_player_collisions(self, now: int) -> int:
        """Столкновения корабля с астероидами: урон по HP корабля и неуязвимость."""
        if now < self.player.invuln_until:
            return 0
        hits = [a for a in self.asteroids if a.rect.colliderect(self.player.rect)]
        if not hits:
            return 0
        for a in hits:
            self.asteroids.remove(a)
            self.fx.add_asteroid_explosion(a.rect.centerx, a.rect.centery, a.rect.width, big=True)
        if self.player.take_damage(PLAYER_HIT_DAMAGE, now):
            self.fx.add_player_hit(*self.player.rect.center)
            self.audio.play_explosion()
        return len(hits)

    def _update(self) -> None:
        now = pygame.time.get_ticks()
        sw, sh = self.screen.get_size()
        self.base.sync_screen(sw, sh)
        self.fire_rate_buff.update(now)
        self.player.speed = self.build.move_speed

        keys = pygame.key.get_pressed()
        self.player.move(keys)
        mouse_target = pygame.mouse.get_pos()
        self.player.aim_at(mouse_target)

        # Падающие временные бонусы
        for buff in self.buffs[:]:
            buff.update()
            if buff.is_offscreen(sh):
                self.buffs.remove(buff)
        collected = collect_buffs(self.player, self.buffs)
        if collected:
            for _ in range(collected):
                self.fire_rate_buff.add_stack(now)
            self.audio.play_buff()

        # Снаряды
        for b in self.bullets[:]:
            b.update()
            if b.is_offscreen(sw, sh):
                self.bullets.remove(b)

        shooting = pygame.mouse.get_pressed()[0] or keys[pygame.K_SPACE]
        if shooting:
            self._fire_weapon(now, mouse_target)

        # Астероиды: пропущенные бьют базу на -10 HP (не волну не прерывают, но идут в зачёт)
        diff = DIFFICULTIES[self.menu.difficulty]
        spawn_buffs(self.buffs)
        base_hits = 0
        for a in self.asteroids[:]:
            a.update()
            if a.rect.top > sh - self.base.height:
                self.asteroids.remove(a)
                self.base.take_damage()
                base_hits += 1
        if base_hits:
            self.waves.register_misses(base_hits)
            self.fx.add_player_hit(self.player.rect.centerx, sh - self.base.height - 8)
            self.audio.play_explosion()

        # Столкновения корабля с астероидами (по HP, без мгновенной смерти)
        rammed = self._update_player_collisions(now)

        # Попадания снарядов, сплеш ракет и турели
        bullet_kills, splashes, dead_spots, impacts = handle_bullet_hits(self.bullets, self.asteroids)
        turret_spots = self._update_turrets(now)
        turret_kills = len(turret_spots)

        for x, y, sz in dead_spots:
            self.fx.add_asteroid_explosion(x, y, sz)
        for x, y, sz in turret_spots:
            self.fx.add_asteroid_explosion(x, y, sz)
        for x, y, r in splashes:
            self.fx.add_splash_explosion(x, y, r)
        # Искры для пуль, которые попали в астероид, но не убили его
        for ix, iy in impacts:
            self.fx.add_hit_spark(ix, iy)

        total_kills = bullet_kills + turret_kills
        if total_kills:
            earned = total_kills * CREDITS_PER_KILL
            self.credits += earned
            self.score += earned
            self.waves.register_kills(total_kills)
        if rammed:
            self.waves.register_misses(rammed)  # столкнутые с кораблём астероиды тоже выбыли из волны
        if bullet_kills or turret_kills or splashes:
            self.audio.play_explosion()

        wave_done = self.waves.update(
            now, self.asteroids, diff["asteroid_speed"], diff["spawn_interval_ms"]
        )

        if self.player.is_dead or self.base.is_destroyed:
            self.state = GAME_OVER
            self.menu.open_game_over(self.score)
            self.audio.start_menu_music()
            return

        if wave_done:
            self._open_upgrade_shop(now)

    def _draw(self) -> None:
        now = pygame.time.get_ticks()
        self.space_bg.draw(self.screen, speed_mult=1.6 if self.state == PLAYING else 0.35)

        if self.state == GALAXY_MAP:
            self.galaxy_map.draw(self.screen, self.bank_storage.bank)
        elif self.state == MENU:
            self.menu.draw(self.screen, self.bank_storage.bank)
        else:
            # Игровое поле (рисуется и под паузой/магазином)
            self.base.sync_screen(*self.screen.get_size())
            self.base.draw(self.screen)
            sw, _ = self.screen.get_size()
            for i, turret in enumerate(self.turrets):
                tx = round((i + 1) / (len(self.turrets) + 1) * sw)
                turret.draw(self.screen, tx, self.base.rect.top, now)
            self.player.draw(self.screen, now)
            for b in self.bullets:
                b.draw(self.screen)
            for a in self.asteroids:
                a.draw(self.screen)
            for buff in self.buffs:
                buff.draw(self.screen)
            if self.state == PLAYING:
                self.fx.update_and_draw(self.screen)

            self.hud.draw(
                self.screen, self.credits, self.build, len(self.turrets),
                self.fire_rate_buff.stacks, self.waves, now,
                self.player.hp, self.player.max_hp,
            )
            if self.state == PLAYING:
                pygame.draw.circle(self.screen, (190, 225, 255), pygame.mouse.get_pos(), 10, 2)
                pygame.draw.circle(self.screen, (120, 190, 255), pygame.mouse.get_pos(), 3)

            if self.state in (PAUSED, GAME_OVER):
                self.menu.draw(self.screen, self.bank_storage.bank)
            elif self.state == UPGRADE:
                self.shop.draw(
                    self.screen, self.credits, self.bank_storage.bank, self.build, self.shop_note,
                )

        pygame.display.flip()


def main() -> None:
    Game().run()
