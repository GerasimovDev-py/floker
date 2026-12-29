"""Основной игровой цикл, состояния меню/карты/магазина и координация сущностей."""

import math
import random
from pathlib import Path

import pygame

from .audio import SoundManager
from .constants import (
    BANK_DEPOSIT_BONUS,
    BASE_HP_UPGRADE_AMOUNT,
    BASE_REPAIR_FRACTION,
    BUFF_SIZE,
    CREDITS_PER_KILL,
    DIFFICULTIES,
    ENEMY_BUFF_DROP_CHANCE,
    ENEMY_KILL_CREDITS,
    FPS,
    MAX_SQUAD_SOLDIERS,
    MAX_TURRETS,
    MISSILE_KILL_CREDITS,
    PLAYER_HIT_DAMAGE,
    RESOLUTIONS,
    TITLE,
    WAVE_BONUS_BASE,
    WAVE_BONUS_STEP,
    WEAPON_CARD_PRICES,
)
from .entities import (
    Asteroid,
    Base,
    BaseMissile,
    Buff,
    Bullet,
    EnemyBullet,
    EnemyFighter,
    EnemyFrigate,
    FireRateBuff,
    Player,
    Soldier,
    Turret,
)
from .entities.turret import get_pivot_position
from .systems import (
    BankStorage,
    ParticleSystem,
    PlayerBuild,
    WaveManager,
    collect_buffs,
    get_upgrade_cost,
    handle_bullet_hits,
    handle_bullets_vs_enemies,
    handle_bullets_vs_missiles,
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
    def __init__(self, save_path: Path | None = None) -> None:
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        self.bank_storage = BankStorage(path=save_path)
        saved_settings = self.bank_storage.get_settings()
        initial_resolution = RESOLUTIONS[saved_settings["resolution_index"]]
        self.screen = pygame.display.set_mode(initial_resolution)
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()

        self.space_bg = SpaceBackground()
        self.hud = Hud()
        self.audio = SoundManager()
        self.menu = Menu(on_ui_sound=self.audio.play_ui_click)
        self.menu.resolution_index = saved_settings["resolution_index"]
        self.menu.sfx_volume = saved_settings["sfx_volume"]
        self.menu.music_volume = saved_settings["music_volume"]
        saved_difficulty = self.bank_storage.get_difficulty()
        if saved_difficulty is not None:
            self.menu.difficulty = saved_difficulty
        self.galaxy_map = GalaxyMap()
        self.shop = UpgradeShopUI()

        self.state = MENU
        self.current_level = 1
        self.build = PlayerBuild()
        self.turrets: list[Turret] = []

        self.player = Player()
        self.bullets: list[Bullet] = []
        self.asteroids: list[Asteroid] = []
        self.enemies: list[EnemyFighter | EnemyFrigate] = []
        self.enemy_bullets: list[EnemyBullet] = []
        self.missiles: list[BaseMissile] = []
        self.soldiers: list[Soldier] = []
        self.enemy_alert_until = 0
        self.frigate_alert_until = 0
        self.missile_alert_until = 0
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
        self.enemies.clear()
        self.enemy_bullets.clear()
        self.missiles.clear()
        self.soldiers.clear()
        self.enemy_alert_until = 0
        self.frigate_alert_until = 0
        self.missile_alert_until = 0
        self.buffs.clear()
        self.fx.clear()
        self.fire_rate_buff = FireRateBuff()
        self.base = Base()
        self.player = Player()
        self.player.speed = self.build.move_speed
        now = pygame.time.get_ticks()
        self.waves.reset(now, level=level)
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
        for enemy in self.enemies:
            enemy.shift_time(delta)
        for missile in self.missiles:
            missile.shift_time(delta)
        for soldier in self.soldiers:
            soldier.shift_time(delta)
        for attr in ("enemy_alert_until", "frigate_alert_until", "missile_alert_until"):
            val = getattr(self, attr)
            if val > 0:
                setattr(self, attr, val + delta)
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
        self.enemies.clear()
        self.enemy_bullets.clear()
        self.missiles.clear()
        self.enemy_alert_until = 0
        self.frigate_alert_until = 0
        self.missile_alert_until = 0
        choices = roll_upgrades(self.build, 3, allow_repair=self.base.hp < self.base.max_hp)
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
        fresh = reroll_upgrades(self.build, self.shop.choices, 3, allow_repair=self.base.hp < self.base.max_hp)
        self.shop.replace_choices(fresh)
        self.shop_note = f"Карты обновлены за {cost} кред. Следующий реролл: {self.shop.reroll_cost} кред."
        self.audio.play_ui_click()

    def _sync_soldiers(self) -> None:
        target = min(MAX_SQUAD_SOLDIERS, max(0, self.build.levels.get("squad", 0)))
        sw = self.screen.get_width()
        while len(self.soldiers) < target:
            idx = len(self.soldiers)
            slot_x = sw * ((idx + 0.5) / max(1, target))
            self.soldiers.append(Soldier(idx, slot_x))
        if len(self.soldiers) > target:
            del self.soldiers[target:]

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
        if key in ("minigun", "rocket") and self.build.weapon_chosen:
            self.shop_note = "Тип оружия уже выбран и закреплён до конца уровня."
            self.audio.play_ui_click()
            return
        if key == "turret" and len(self.turrets) >= MAX_TURRETS:
            self.shop_note = "На базе уже установлен максимум турелей."
            self.audio.play_ui_click()
            return
        if key == "squad" and self.build.levels.get("squad", 0) >= MAX_SQUAD_SOLDIERS:
            self.shop_note = "Оперативная группа укомплектована до максимума."
            self.audio.play_ui_click()
            return
        if key == "repair" and self.base.hp >= self.base.max_hp:
            self.shop_note = "База уже полностью исправна — ремонт не нужен."
            self.audio.play_ui_click()
            return

        self.credits -= cost
        if key == "base_hp":
            self.build.add_level("base_hp")
            self.base.max_hp += BASE_HP_UPGRADE_AMOUNT
            self.base.hp = min(self.base.max_hp, self.base.hp + BASE_HP_UPGRADE_AMOUNT)
        elif key == "turret":
            if len(self.turrets) < MAX_TURRETS:
                self.turrets.append(Turret(len(self.turrets)))
                self.build.levels["turret"] = len(self.turrets)
        elif key in ("minigun", "rocket"):
            self.build.select_weapon(key)
        elif key == "repair":
            heal = max(1, round(self.base.max_hp * BASE_REPAIR_FRACTION))
            self.base.hp = min(self.base.max_hp, self.base.hp + heal)
            self.build.add_level("repair")
        else:
            self.build.add_level(key)

        self._sync_soldiers()
        self.shop.mark_bought(index)
        if key in WEAPON_CARD_PRICES:
            # Сразу убираем остальные карты оружия из открытого магазина — тип уже выбран
            pool = [k for k in roll_upgrades(self.build, 12) if k not in self.shop.choices]
            for j, existing in enumerate(self.shop.choices):
                if j != index and existing in WEAPON_CARD_PRICES and pool:
                    self.shop.choices[j] = pool.pop(0)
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
        self.enemies.clear()
        self.enemy_bullets.clear()
        self.missiles.clear()
        self.enemy_alert_until = 0
        self.frigate_alert_until = 0
        self.missile_alert_until = 0
        self.waves.start_rest(now)  # полноценный отдых WAVE_REST_MS до спавна новой волны
        self.state = PLAYING
        self.last_shot = now
        self.shop_note = ""
        self.audio.pause_music()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._save_menu_settings()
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
                # Экран выбора показывается только пока сложность ни разу не сохранена
                if self.bank_storage.get_difficulty() is not None:
                    self._open_galaxy_map()
                else:
                    self.menu.open_difficulty()
            elif action and action.startswith("difficulty:"):
                chosen = action.split(":", 1)[1]
                self.menu.difficulty = chosen
                self.bank_storage.set_difficulty(chosen)
                self._open_galaxy_map()
            elif action == "difficulty_changed":
                self.bank_storage.set_difficulty(self.menu.difficulty)
            elif action == "restart":
                self._start_game(self.current_level)
            elif action == "resume":
                self._resume_game()
            elif action == "main_menu":
                self._go_to_main_menu()
            elif action == "resolution_changed":
                self._apply_resolution()
                self._save_menu_settings()
            elif action == "sfx_volume_changed":
                self.audio.set_sfx_volume(self.menu.sfx_volume / 100)
                self._save_menu_settings()
                self.audio.play_shoot()
            elif action == "music_volume_changed":
                self.audio.set_music_volume(self.menu.music_volume / 100)
                self._save_menu_settings()
            elif action == "quit":
                self._save_menu_settings()
                self.running = False

    def _apply_resolution(self) -> None:
        size = RESOLUTIONS[self.menu.resolution_index]
        self.screen = pygame.display.set_mode(size)
        self.base.sync_screen(*size)

    def _save_menu_settings(self) -> None:
        self.bank_storage.update_settings(
            resolution_index=self.menu.resolution_index,
            sfx_volume=self.menu.sfx_volume,
            music_volume=self.menu.music_volume,
        )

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

    @staticmethod
    def _turret_x_positions(count: int, screen_width: int) -> list[int]:
        return [round((i + 1) / (count + 1) * screen_width) for i in range(count)]

    def _update_turrets(self, now: int) -> list[tuple[int, int, int]]:
        """Турели надёжно бьют астероиды, по кораблям — 50% попаданий; возвращают сбитые камни."""
        if not self.turrets:
            return []
        sw, _ = self.screen.get_size()
        deck_top = self.base.deck_top
        killed_spots: list[tuple[int, int, int]] = []

        for tx, turret in zip(self._turret_x_positions(len(self.turrets), sw), self.turrets):
            origin = get_pivot_position(tx, deck_top)
            hit_target = turret.update(now, origin, self.asteroids, self.enemies)
            if hit_target is None:
                continue
            if isinstance(hit_target, Asteroid):
                self.fx.add_hit_spark(hit_target.rect.centerx, hit_target.rect.centery)
                if hit_target.hp <= 0 and hit_target in self.asteroids:
                    self.asteroids.remove(hit_target)
                    killed_spots.append((hit_target.rect.centerx, hit_target.rect.centery, hit_target.rect.width))
            else:
                # Корабль получил урон; его гибель и награда собираются в _collect_enemy_deaths
                self.fx.add_hit_spark(*hit_target.rect.center)
        return killed_spots

    def _spawn_scheduled_enemies(self, now: int, sw: int) -> None:
        active_fighters = sum(1 for e in self.enemies if not getattr(e, "is_frigate", False))
        if self.current_level == 1:
            # Если камни уже расстреляны и истребителей в небе нет — следующее звено не заставляет ждать зря
            hurry = active_fighters == 0 and not self.asteroids and self.waves.spawned >= self.waves.total
            group_count = self.waves.enemy_group_to_spawn(now, active_fighters, hurry=hurry)
            if group_count > 0:
                lanes = (0.50, 0.28, 0.72, 0.20, 0.80)
                base_lane = lanes[(self.waves.enemies_spawned // max(1, group_count)) % len(lanes)]
                first_of_wave = self.waves.enemies_spawned == group_count
                for k in range(group_count):
                    offset = (k - (group_count - 1) / 2) * 0.14 + random.uniform(-0.025, 0.025)
                    lane = max(0.13, min(0.87, base_lane + offset))
                    fighter = EnemyFighter(
                        lane * sw,
                        wave=self.waves.wave,
                        difficulty=self.menu.difficulty,
                        anchor_rx=lane,
                    )
                    fighter.y -= k * 42.0  # лёгкий строй эшелоном при влёте звена
                    fighter.rect.center = (round(fighter.x), round(fighter.y))
                    self.enemies.append(fighter)
                if first_of_wave:
                    self.enemy_alert_until = now + 3200

        active_frigates = sum(1 for e in self.enemies if getattr(e, "is_frigate", False))
        if self.current_level == 1 and self.waves.should_spawn_frigate(now, active_frigates):
            lanes = (0.50, 0.26, 0.74)
            idx = self.waves.frigates_spawned - 1
            lane = max(0.18, min(0.82, lanes[idx % len(lanes)] + random.uniform(-0.04, 0.04)))
            self.enemies.append(EnemyFrigate(
                lane * sw, wave=self.waves.wave,
                difficulty=self.menu.difficulty, anchor_rx=lane,
            ))
            self.frigate_alert_until = now + 3200

    def _update_enemies(self, now: int, sw: int, sh: int) -> bool:
        """Двигает истребители/фрегаты и вражеские снаряды. True — корабль игрока получил урон."""
        self._spawn_scheduled_enemies(now, sw)
        fired_any = False
        missiles_launched_now = False
        for enemy in self.enemies:
            if getattr(enemy, "is_frigate", False):
                was_phase = enemy.missile_phase
                prev_launched = enemy.missiles_launched
                shots = enemy.update(now, self.player, sw, sh, self.asteroids, self.enemies, missiles_out=self.missiles)
                if not was_phase and enemy.missile_phase:
                    self.missile_alert_until = now + 3600
                if enemy.missiles_launched > prev_launched:
                    missiles_launched_now = True
            else:
                shots = enemy.update(now, self.player, sw, sh, self.asteroids, self.enemies)
            if shots:
                self.enemy_bullets.extend(shots)
                fired_any = True
        if fired_any:
            self.audio.play_enemy_shoot()
        if missiles_launched_now:
            self.audio.play_missile_launch()

        for b in self.enemy_bullets[:]:
            b.update()
            if b.is_offscreen(sw, sh):
                self.enemy_bullets.remove(b)

        player_hit = False
        for b in self.enemy_bullets[:]:
            if b.rect.colliderect(self.player.rect):
                self.enemy_bullets.remove(b)
                self.fx.add_hit_spark(*b.rect.center)
                if self.player.take_damage(b.damage, now):
                    player_hit = True
                    self.fx.add_player_hit(*self.player.rect.center)

        # Таран вражеского корабля: урон кораблю игрока и серьёзный урон истребителю
        for e in self.enemies[:]:
            if e.hp > 0 and e.collides_rect(self.player.rect) and now >= self.player.invuln_until:
                if self.player.take_damage(PLAYER_HIT_DAMAGE, now):
                    player_hit = True
                    e.take_damage(45, now, self.player.rect.center)
                    self.fx.add_player_hit(*self.player.rect.center)
        return player_hit

    def _collect_enemy_deaths(self) -> int:
        """Убирает уничтоженные вражеские корабли, выдаёт награду один раз и с шансом оставляет бафф."""
        dead = [e for e in self.enemies if e.hp <= 0]
        for e in dead:
            self.enemies.remove(e)
            x, y = e.rect.center
            self.fx.add_ship_explosion(x, y, big=True)
            reward = getattr(e, "credit_reward", ENEMY_KILL_CREDITS)
            self.credits += reward
            self.score += reward
            drop_chance = getattr(e, "buff_drop_chance", ENEMY_BUFF_DROP_CHANCE)
            if random.random() < drop_chance:
                sw, sh = self.screen.get_size()
                bx = max(4, min(sw - BUFF_SIZE - 4, x - BUFF_SIZE // 2))
                by = max(0, min(sh - BUFF_SIZE * 3, y - BUFF_SIZE // 2))
                self.buffs.append(Buff(bx, by))
        return len(dead)

    def _drain_frigate_missiles(self, now: int) -> bool:
        """Забирает аварийные залпы фрегатов, пущенные прямо в момент урона (даже при гибели в этот кадр)."""
        added = False
        for e in self.enemies:
            if getattr(e, "is_frigate", False) and e.pending_missiles:
                self.missiles.extend(e.drain_missiles())
                added = True
        if added:
            self.missile_alert_until = max(self.missile_alert_until, now + 3200)
        return added

    def _update_missiles(self, now: int) -> bool:
        """Перемещает ракеты к базе; вернувшиеся True — база получила урон от ракет."""
        hit_base = False
        for m in self.missiles[:]:
            if m.update(now):
                self.missiles.remove(m)
                self.base.take_damage(m.damage_to_base)
                self.fx.add_ship_explosion(m.rect.centerx, self.base.deck_top + 6, big=True)
                hit_base = True
        return hit_base

    def _collect_missile_deaths(self) -> int:
        """Перехваченные игроком ракеты взрываются в воздухе и приносят награду."""
        dead = [m for m in self.missiles if m.hp <= 0]
        for m in dead:
            self.missiles.remove(m)
            self.fx.add_ship_explosion(m.x, m.y, big=False)
            self.credits += MISSILE_KILL_CREDITS
            self.score += MISSILE_KILL_CREDITS
        return len(dead)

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

        self._sync_soldiers()
        keys = pygame.key.get_pressed()
        self.player.move(keys, dt_s=1.0 / FPS)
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

        # Бойцы оперативной группы патрулируют фундамент и стреляют боевыми автоматами по астероидам
        soldier_fired = False
        for soldier in self.soldiers:
            shot = soldier.update(now, sw, self.base.deck_top, self.asteroids)
            if shot is not None:
                self.bullets.append(shot)
                soldier_fired = True
        if soldier_fired:
            self.audio.play_soldier_shoot()

        # Перемещение ракет к базе (удар — 50 HP базе), затем перехват снарядами игрока
        missile_hit_base = self._update_missiles(now)

        # Попадания снарядов по астероидам, затем бои с истребителями/фрегатами, турели и перехват ракет
        bullet_kills, splashes, dead_spots, impacts = handle_bullet_hits(self.bullets, self.asteroids)
        player_hit_by_enemy = self._update_enemies(now, sw, sh)
        fr_salvo_now = self._drain_frigate_missiles(now)
        enemy_splashes, enemy_impacts = handle_bullets_vs_enemies(self.bullets, self.enemies, now)
        m_splashes, m_impacts = handle_bullets_vs_missiles(self.bullets, self.missiles)
        turret_spots = self._update_turrets(now)
        turret_kills = len(turret_spots)
        if self._drain_frigate_missiles(now):
            fr_salvo_now = True
        enemy_killed = self._collect_enemy_deaths()
        missile_killed = self._collect_missile_deaths()

        for x, y, sz in dead_spots:
            self.fx.add_asteroid_explosion(x, y, sz)
        for x, y, sz in turret_spots:
            self.fx.add_asteroid_explosion(x, y, sz)
        for x, y, r in splashes + enemy_splashes + m_splashes:
            self.fx.add_splash_explosion(x, y, r)
        for ix, iy in impacts + enemy_impacts + m_impacts:
            self.fx.add_hit_spark(ix, iy)

        # Кредиты и прогресс волны по астероидам считаются отдельно от награды за истребители
        total_kills = bullet_kills + turret_kills
        if total_kills:
            earned = total_kills * CREDITS_PER_KILL
            self.credits += earned
            self.score += earned
            self.waves.register_kills(total_kills)
        if rammed:
            self.waves.register_misses(rammed)  # столкнутые с кораблём астероиды тоже выбыли из волны
        if fr_salvo_now:
            self.audio.play_missile_launch()
        if total_kills or enemy_killed or missile_killed or player_hit_by_enemy or missile_hit_base or splashes:
            self.audio.play_explosion()

        wave_done = self.waves.update(
            now, self.asteroids, diff["asteroid_speed"], diff["spawn_interval_ms"],
            active_enemies=len(self.enemies), active_missiles=len(self.missiles),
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
            self.galaxy_map.draw(
                self.screen, self.bank_storage.bank, DIFFICULTIES[self.menu.difficulty]["label"]
            )
        elif self.state == MENU:
            self.menu.draw(self.screen, self.bank_storage.bank)
        else:
            # Игровое поле (рисуется и под паузой/магазином)
            self.base.sync_screen(*self.screen.get_size())
            self.base.draw(self.screen)
            sw, _ = self.screen.get_size()
            deck_top = self.base.deck_top
            for tx, turret in zip(self._turret_x_positions(len(self.turrets), sw), self.turrets):
                turret.draw(self.screen, tx, deck_top, now)
            for soldier in self.soldiers:
                soldier.draw(self.screen, deck_top, now)
            self.base.draw_front_handrail(self.screen)
            self.player.draw(self.screen, now)
            for a in self.asteroids:
                a.draw(self.screen)
            for enemy in self.enemies:
                enemy.draw(self.screen, now)
            for missile in self.missiles:
                missile.draw(self.screen, now)
            for b in self.bullets:
                b.draw(self.screen)
            for eb in self.enemy_bullets:
                eb.draw(self.screen)
            for buff in self.buffs:
                buff.draw(self.screen)
            if self.state == PLAYING:
                self.fx.update_and_draw(self.screen)

            fighter_count = sum(1 for e in self.enemies if not getattr(e, "is_frigate", False))
            frigate_count = sum(1 for e in self.enemies if getattr(e, "is_frigate", False))
            if self.missiles:
                fnotice = "ТРЕВОГА: сбейте ракеты, летящие по базе!"
            elif now < self.missile_alert_until:
                fnotice = "ТРЕВОГА: фрегат запускает ракеты!"
            elif now < self.frigate_alert_until:
                fnotice = "ВНИМАНИЕ: тяжёлый фрегат!"
            else:
                fnotice = ""
            self.hud.draw(
                self.screen, self.credits, self.build, len(self.turrets),
                self.fire_rate_buff.stacks, self.waves, now,
                self.player.hp, self.player.max_hp,
                enemy_count=fighter_count, enemy_alert=now < self.enemy_alert_until,
                frigate_count=frigate_count,
                frigates_left=self.waves.frigates_left(frigate_count),
                frigate_notice=fnotice,
            )
            if self.state == PLAYING:
                pygame.draw.circle(self.screen, (190, 225, 255), pygame.mouse.get_pos(), 10, 2)
                pygame.draw.circle(self.screen, (120, 190, 255), pygame.mouse.get_pos(), 3)

            if self.state in (PAUSED, GAME_OVER):
                self.menu.draw(self.screen, self.bank_storage.bank)
            elif self.state == UPGRADE:
                self.shop.draw(
                    self.screen, self.credits, self.bank_storage.bank, self.build, self.shop_note,
                    base_hp=self.base.hp, base_max_hp=self.base.max_hp,
                )

        pygame.display.flip()


def main() -> None:
    Game().run()
