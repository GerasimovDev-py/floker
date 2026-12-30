"""Основной игровой цикл, состояния меню/карты/магазина и координация сущностей."""

import math
import random
from pathlib import Path

import pygame

from .audio import SoundManager
from .paths import apply_windows_app_identity, resource_dir
from .constants import (
    BANK_DEPOSIT_BONUS,
    BOSS_CUTSCENE_MS,
    BOSS_CUTSCENE_ZOOM,
    BOSS_DRONE_KILL_CREDITS,
    BOSS_DRONE_KILL_XP,
    BOSS_KILL_CREDITS,
    BOSS_KILL_XP,
    BOSS_SPRITE_H,
    BOSS_TARGET_Y_FRAC,
    LEVEL_COMPLETE_BANK_BONUS,
    STATION_BULLET_SPEED_PER_LVL,
    STATION_DASH_CD_REDUCTION_PER_LVL,
    STATION_DASH_RANGE_PER_LVL,
    STATION_HP_BONUS_PER_LVL,
    STATION_SPEED_MULT_PER_LVL,
    XP_ASTEROID_KILL,
    XP_FIGHTER_KILL,
    XP_FRIGATE_KILL,
    XP_LEVEL_COMPLETE,
    XP_MISSILE_KILL,
    XP_WAVE_CLEAR_BASE,
    XP_WAVE_CLEAR_PER_WAVE,
    BASE_HP_UPGRADE_AMOUNT,
    CAMERA_SHAKE_DASH_PX,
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
    PLAYER_MAX_HP,
    RESOLUTIONS,
    TITLE,
    TOTAL_LEVELS,
    TOTAL_WAVES,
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
    EnemyDreadnought,
    EnemyFighter,
    EnemyFrigate,
    FireRateBuff,
    Player,
    Soldier,
    Turret,
)
from .entities.turret import get_pivot_position
from .textures import get_texture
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
from .ui.galaxy_map import _PLANET_NAMES
from .ui.station import SpaceStationUI
from .ui.fonts import draw_text

MENU = "menu"
GALAXY_MAP = "galaxy_map"
PLAYING = "playing"
PAUSED = "paused"
UPGRADE = "upgrade"
GAME_OVER = "game_over"
LEVEL_COMPLETE = "level_complete"
STATION = "station"


class Game:
    def __init__(self, save_path: Path | None = None) -> None:
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        apply_windows_app_identity()
        self._set_window_icon()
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
        self.galaxy_map.unlocked_levels = self.bank_storage.get_unlocked_levels()
        self.galaxy_map.completed_levels = self.bank_storage.get_completed_levels()
        self.galaxy_map.player_level = self.bank_storage.get_player_level()
        self.galaxy_map.player_xp = self.bank_storage.get_xp()
        self.shop = UpgradeShopUI()
        self.station_ui = SpaceStationUI()
        self._pending_map_reward: tuple[int, int] | None = None
        self.level_up_notice_until = 0
        self.level_up_notice_text = ""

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
        self.boss: EnemyDreadnought | None = None
        self.cutscene_start = 0
        self.cutscene_until = 0
        self._cutscene_last_ms: int | None = None
        self.scene_canvas: pygame.Surface | None = None
        self.boss_notice_text = ""
        self.boss_notice_until = 0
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
        self.shake_until = 0
        self.shop_note = ""
        self.running = True

        self.audio.set_sfx_volume(self.menu.sfx_volume / 100)
        self.audio.set_music_volume(self.menu.music_volume / 100)
        self.audio.start_menu_music()

    def _set_window_icon(self) -> None:
        """Устанавливает иконку окна и панели задач (до создания окна set_mode это важно для Windows)."""
        try:
            icon_path = resource_dir() / "assets" / "icon_256.png"
            if icon_path.exists():
                icon = pygame.image.load(str(icon_path))
                pygame.display.set_icon(icon)
        except pygame.error:
            pass

    def _shutdown(self) -> None:
        """Корректно останавливает звук и SDL при любом выходе из цикла (крестик, Alt+F4, F5-перезапуск не мешает)."""
        self.audio.shutdown()
        pygame.quit()

    def run(self) -> None:
        try:
            while self.running:
                self.clock.tick(FPS)
                self._handle_events()
                if self.state == PLAYING:
                    self._update()
                self._draw()
        finally:
            self._shutdown()

    def _start_game(self, level: int = 1) -> None:
        self.current_level = level
        self.build = PlayerBuild()
        self.turrets.clear()
        self.bullets.clear()
        self.asteroids.clear()
        self.enemies.clear()
        self.enemy_bullets.clear()
        self.missiles.clear()
        self.boss = None
        self.cutscene_start = 0
        self.cutscene_until = 0
        self._cutscene_last_ms = None
        self.boss_notice_text = ""
        self.boss_notice_until = 0
        self.soldiers.clear()
        self.enemy_alert_until = 0
        self.frigate_alert_until = 0
        self.missile_alert_until = 0
        self.buffs.clear()
        self.fx.clear()
        self.fire_rate_buff = FireRateBuff()
        self.base = Base()
        self.player = Player()
        # Постоянные улучшения Космической станции применяются к кораблю в начале забега
        st = self.bank_storage.get_stat_levels()
        bonus_hp = st["ship_hp"] * STATION_HP_BONUS_PER_LVL
        self.player.max_hp = PLAYER_MAX_HP + bonus_hp
        self.player.hp = self.player.max_hp
        self.player.station_speed_mult = 1.0 + st["ship_speed"] * STATION_SPEED_MULT_PER_LVL
        self.player.station_bullet_speed_mult = 1.0 + st["bullet_speed"] * STATION_BULLET_SPEED_PER_LVL
        self.player.dash_cooldown_mult = max(0.4, 1.0 - st["dash_cooldown"] * STATION_DASH_CD_REDUCTION_PER_LVL)
        self.player.dash_range_mult = 1.0 + st["dash_range"] * STATION_DASH_RANGE_PER_LVL
        self.player.speed = self.build.move_speed * self.player.station_speed_mult
        self.level_up_notice_until = 0
        self.level_up_notice_text = ""
        now = pygame.time.get_ticks()
        self.waves.reset(now, level=level)
        self.credits = 0
        self.score = 0
        self.last_shot = now - self.build.shoot_delay()
        self.shake_until = 0
        self.state = PLAYING
        self.audio.pause_music()

    def _open_galaxy_map(self) -> None:
        self.bank_storage.save()
        self.galaxy_map.unlocked_levels = self.bank_storage.get_unlocked_levels()
        self.galaxy_map.completed_levels = self.bank_storage.get_completed_levels()
        self.galaxy_map.player_level = self.bank_storage.get_player_level()
        self.galaxy_map.player_xp = self.bank_storage.get_xp()
        if self._pending_map_reward is not None:
            lvl, bonus = self._pending_map_reward
            self._pending_map_reward = None
            self.bank_storage.deposit(bonus)
            planet_name = _PLANET_NAMES[lvl - 1]
            self.galaxy_map.show_banner(
                f"Поздравляем! Планета «{planet_name}» пройдена!", bonus=bonus, duration_ms=14000
            )
        self.state = GALAXY_MAP
        self.audio.start_menu_music()

    def _open_station(self) -> None:
        self.station_ui.open()
        self.state = STATION
        self.audio.play_ui_click()

    def _award_xp(self, amount: int) -> None:
        """Начисляет игроку опыт; при повышении уровня даёт фанфары, уведомление и лечит корабль на +15 HP."""
        if amount <= 0:
            return
        gained = self.bank_storage.add_xp(amount)
        if gained:
            now = pygame.time.get_ticks()
            self.level_up_notice_until = now + 3800
            self.level_up_notice_text = f"УРОВЕНЬ ПОВЫШЕН! Теперь уровень игрока: {gained[-1]}"
            self.player.hp = min(self.player.max_hp, self.player.hp + 15 * len(gained))
            self.audio.play_buff()

    def _complete_level(self, now: int) -> None:
        """Завершает уровень после 15-й волны: открывает следующую планету и запоминает награду для карты."""
        level = self.current_level
        self.bank_storage.mark_level_completed(level)
        next_level = level + 1 if level < TOTAL_LEVELS else None
        if next_level is not None:
            self.bank_storage.unlock_level(next_level)
            self.galaxy_map.unlocked_levels = self.bank_storage.get_unlocked_levels()
            self.galaxy_map.selected_level = next_level
        self.galaxy_map.completed_levels = self.bank_storage.get_completed_levels()
        self._award_xp(XP_WAVE_CLEAR_BASE + XP_WAVE_CLEAR_PER_WAVE * self.waves.wave + XP_LEVEL_COMPLETE)
        self._pending_map_reward = (level, LEVEL_COMPLETE_BANK_BONUS)

        bonus = WAVE_BONUS_BASE + WAVE_BONUS_STEP * self.waves.wave
        self.credits += bonus
        self.score += bonus
        self.asteroids.clear()
        self.enemies.clear()
        self.enemy_bullets.clear()
        self.missiles.clear()
        self.enemy_alert_until = 0
        self.frigate_alert_until = 0
        self.missile_alert_until = 0
        self.shake_until = 0
        self.boss = None
        self.cutscene_until = 0

        next_name = _PLANET_NAMES[next_level - 1] if next_level is not None else ""
        self.menu.open_level_complete(level, self.score, next_level, next_name)
        self.state = LEVEL_COMPLETE
        self.audio.play_buff()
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
        self.player.shift_time(delta)
        self.shake_until = 0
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
        self._award_xp(XP_WAVE_CLEAR_BASE + XP_WAVE_CLEAR_PER_WAVE * wave_num)
        self.bank_storage.save()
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
            if event.type in (pygame.QUIT, pygame.WINDOWCLOSE):
                # Крестик окна, Alt+F4 и «Завершить задачу» в диспетчере задач шлют мягкое закрытие окна
                try:
                    self.bank_storage.save()
                    self._save_menu_settings()
                except Exception:
                    pass
                self.running = False
                continue

            if self.state == PLAYING:
                if self.boss is not None and self.boss.state == "cutscene":
                    # Во время кат-сцены ввод только пропускает обзор (Пробел / Enter / ЛКМ / Esc)
                    if (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1) or (
                        event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE)
                    ):
                        self._finish_cutscene(pygame.time.get_ticks())
                    continue
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self._pause_game()
                elif event.type == pygame.KEYDOWN and event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                    self._trigger_player_dash()
                continue

            if self.state == GALAXY_MAP:
                action = self.galaxy_map.handle_event(event)
                if action == "open_station":
                    self._open_station()
                elif action and action.startswith("start_level"):
                    try:
                        lvl = int(action.split(":", 1)[1]) if ":" in action else int(action.rsplit("_", 1)[1])
                    except (ValueError, IndexError):
                        lvl = 1
                    if lvl in self.bank_storage.get_unlocked_levels():
                        self._start_game(lvl)
                elif action == "back":
                    self._go_to_main_menu()
                continue

            if self.state == STATION:
                result = self.station_ui.handle_event(event, self.bank_storage)
                if result == "back":
                    self._open_galaxy_map()
                elif result == "bought":
                    self.audio.play_buff()
                elif result == "denied":
                    self.audio.play_ui_click()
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
            elif action == "to_galaxy_map":
                self._open_galaxy_map()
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

    def _trigger_player_dash(self, now: int | None = None) -> bool:
        """Запускает рывок игрока: эффекты частиц, звук форсажа и лёгкий отклик камеры."""
        now = pygame.time.get_ticks() if now is None else now
        sw, sh = self.screen.get_size()
        try:
            keys = pygame.key.get_pressed()
        except pygame.error:
            keys = None
        ok = self.player.try_dash(now, pygame.mouse.get_pos(), keys=keys, sw=sw, sh=sh)
        if ok:
            cx, cy = self.player.rect.center
            self.fx.add_dash_burst(cx, cy, self.player.dash_dir_x, self.player.dash_dir_y)
            self.audio.play_dash()
            if CAMERA_SHAKE_DASH_PX > 0:
                self.shake_until = now + 140
        return ok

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
        cx, cy = self.player.rect.center
        base_ang = math.atan2(target[1] - cy, target[0] - cx)
        step_ang = math.radians(9 if is_rocket else 6.5)
        # Снаряды стартуют у носовой части по линии огня и рисуются под корпусом — вылетают из-под корабля
        muzzle_offset = 22.0 if is_rocket else 24.0
        disp = pygame.display.get_surface()
        sw, sh = disp.get_size() if disp else (1920, 1080)

        for i in range(count):
            offset_idx = i - (count - 1) / 2
            ang = base_ang + offset_idx * step_ang
            direction = (math.cos(ang), math.sin(ang))
            sx = max(4, min(sw - 4, cx + direction[0] * muzzle_offset))
            sy = max(4, min(sh - 4, cy + direction[1] * muzzle_offset))
            self.bullets.append(
                Bullet(
                    round(sx), round(sy), direction,
                    damage=self.build.base_damage,
                    speed_mult=self.build.bullet_speed_mult * self.player.station_bullet_speed_mult,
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
            ship_targets = list(self.enemies)
            if self.boss is not None and self.boss.hp > 0:
                # Сначала турели помогают сбивать дронов, затем бьют линкор (если поле снято)
                ship_targets += [d for d in self.boss.drones if d.alive] + [self.boss]
            hit_target = turret.update(now, origin, self.asteroids, ship_targets)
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
        # После первого звена, как только в небе не осталось истребителей, следующее влетает сразу — без скучных пауз
        hurry = active_fighters == 0 and self.waves.enemies_spawned > 0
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
        if self.waves.should_spawn_frigate(now, active_frigates):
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
            if e.hp > 0 and e.collides_rect(self.player.rect) and not self.player.is_invulnerable(now):
                if self.player.take_damage(PLAYER_HIT_DAMAGE, now):
                    player_hit = True
                    e.take_damage(45, now, self.player.rect.center)
                    self.fx.add_player_hit(*self.player.rect.center)
        return player_hit

    def _collect_enemy_deaths(self) -> int:
        """Убирает уничтоженные вражеские корабли, выдаёт награду один раз и с шансом оставляет бафф."""
        dead = [e for e in self.enemies if e.hp <= 0]
        xp_gain = 0
        for e in dead:
            self.enemies.remove(e)
            x, y = e.rect.center
            self.fx.add_ship_explosion(x, y, big=True)
            reward = getattr(e, "credit_reward", ENEMY_KILL_CREDITS)
            self.credits += reward
            self.score += reward
            xp_gain += XP_FRIGATE_KILL if getattr(e, "is_frigate", False) else XP_FIGHTER_KILL
            drop_chance = getattr(e, "buff_drop_chance", ENEMY_BUFF_DROP_CHANCE)
            if random.random() < drop_chance:
                sw, sh = self.screen.get_size()
                bx = max(4, min(sw - BUFF_SIZE - 4, x - BUFF_SIZE // 2))
                by = max(0, min(sh - BUFF_SIZE * 3, y - BUFF_SIZE // 2))
                self.buffs.append(Buff(bx, by))
        if xp_gain > 0:
            self._award_xp(xp_gain)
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
        if dead:
            self._award_xp(len(dead) * XP_MISSILE_KILL)
        return len(dead)

    def _update_player_collisions(self, now: int) -> int:
        """Столкновения корабля с астероидами: урон по HP корабля и неуязвимость (включая неуязвимость дэша)."""
        if self.player.is_invulnerable(now):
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

    # ---------- Босс финальной волны и кат-сцена ----------

    def _in_cutscene(self, now: int) -> bool:
        return self.boss is not None and self.boss.state == "cutscene" and now < self.cutscene_until

    def _start_boss_cutscene(self, now: int, sw: int, sh: int) -> None:
        """Начинает волну линкора: очищает небо от других врагов и запускает обзор-кат-сцену."""
        self.asteroids.clear()
        self.enemies.clear()
        self.enemy_bullets.clear()
        self.missiles.clear()
        self.bullets.clear()
        self.fx.clear()

        boss = EnemyDreadnought(sw * 0.5, sw, sh)
        boss.target_y = sh * BOSS_TARGET_Y_FRAC
        boss.y = -BOSS_SPRITE_H * 0.8
        self.boss = boss
        self.waves.mark_boss_spawned()
        self.cutscene_start = now
        self.cutscene_until = now + BOSS_CUTSCENE_MS
        self._cutscene_last_ms = now
        self.level_up_notice_until = 0
        self.audio.play_missile_launch()
        self.audio.play_dash()

    def _finish_cutscene(self, now: int) -> None:
        if self.boss is not None and self.boss.state == "cutscene":
            self.boss.start_combat(now)
            self.boss_notice_text = "Уничтожьте 2 дронов перед линкором, чтобы снять защитное поле!"
            self.boss_notice_until = now + 6500
        self.cutscene_until = 0
        self.cutscene_start = 0
        self._cutscene_last_ms = None

    def _update_boss(self, now: int, sw: int, sh: int) -> None:
        if self.boss is None:
            return
        boss = self.boss
        prev_field = boss.field_active
        shots = boss.update(now, self.player, sw, sh)
        if not prev_field and boss.field_active:
            self.boss_notice_text = "Линкор выпустил новую пару дронов — защитное поле снова активно!"
            self.boss_notice_until = now + 5200
            self.audio.play_missile_launch()
        if shots:
            self.enemy_bullets.extend(shots)
            self.audio.play_enemy_shoot()

        # Пули игрока: сначала бьют дронов, затем упираются в непробиваемое поле или в броню линкора
        for b in self.bullets[:]:
            if b not in self.bullets:
                continue
            bx, by = b.rect.center
            drone = boss.collides_drone(bx, by, pad=b.rect.width * 0.35)
            if drone is not None:
                self.bullets.remove(b)
                drone.take_damage(b.damage, now)
                self.fx.add_hit_spark(bx, by)
                continue
            if boss.field_active and boss.point_in_field(bx, by, pad=b.rect.width * 0.3):
                # Непробиваемое поле полностью поглощает снаряды игрока (включая ракеты)
                self.bullets.remove(b)
                boss.register_field_impact(bx, by, now)
                continue
            if boss.point_in_hull(bx, by, pad=b.rect.width * 0.35):
                self.bullets.remove(b)
                boss.take_damage(b.damage, now, (bx, by))
                self.fx.add_hit_spark(bx, by)

    def _process_boss_deaths(self, now: int) -> None:
        """Единая обработка смерти дронов (и снятия поля) и гибели линкора от любого источника урона."""
        if self.boss is None:
            return
        boss = self.boss
        drone_killed_now = False
        for d in boss.drones:
            if not (d.alive and d.hp > 0) and not getattr(d, "_rewarded", False):
                d._rewarded = True
                d.alive = False
                self.fx.add_ship_explosion(d.x, d.y, big=False)
                self.audio.play_explosion()
                self.credits += BOSS_DRONE_KILL_CREDITS
                self.score += BOSS_DRONE_KILL_CREDITS
                self._award_xp(BOSS_DRONE_KILL_XP)
                drone_killed_now = True

        if drone_killed_now:
            if boss.on_drone_killed(now):
                self.fx.add_splash_explosion(boss.x, boss.y, 170)
                self.boss_notice_text = "Поле рухнуло! Вся броня линкора под огнём — атакуйте!"
                self.boss_notice_until = now + 6000
            elif boss.field_active:
                self.boss_notice_text = f"Дрон-генератор уничтожен! Поле держится — осталось дронов: {boss.drones_left}"
                self.boss_notice_until = now + 4000

        if boss.hp <= 0:
            for ox, oy in ((0, 0), (-55, -50), (60, -35), (-40, 60), (45, 65)):
                self.fx.add_ship_explosion(boss.x + ox, boss.y + oy, big=True)
            self.fx.add_splash_explosion(boss.x, boss.y, 260)
            for d in boss.drones:
                if d.alive:
                    self.fx.add_ship_explosion(d.x, d.y, big=False)
                    d.alive = False
            self.credits += BOSS_KILL_CREDITS
            self.score += BOSS_KILL_CREDITS
            self._award_xp(BOSS_KILL_XP)
            self.audio.play_explosion()
            self.shake_until = now + 420
            self.boss = None
            self.boss_notice_until = 0

    @staticmethod
    def _smooth01(x: float) -> float:
        x = max(0.0, min(1.0, x))
        return x * x * (3.0 - 2.0 * x)

    def _update(self) -> None:
        now = pygame.time.get_ticks()
        sw, sh = self.screen.get_size()

        # Финальная волна: как только передышка закончилась — запускаем босса с обзором (без других врагов)
        if self.waves.wave >= TOTAL_WAVES and not self.waves.in_break and not self.waves.boss_spawned and self.boss is None:
            self._start_boss_cutscene(now, sw, sh)

        if self.boss is not None and self.boss.state == "cutscene":
            if now < self.cutscene_until:
                dt_s = min(0.05, max(0.01, (now - (self._cutscene_last_ms or now - 16)) / 1000.0))
                self._cutscene_last_ms = now
                t = max(0.0, min(1.0, (now - self.cutscene_start) / BOSS_CUTSCENE_MS))
                t_in = min(1.0, t / 0.52)
                ease = 1.0 - (1.0 - t_in) ** 3
                start_y = -BOSS_SPRITE_H * 0.8
                self.boss.y = start_y + (self.boss.target_y - start_y) * ease
                deploy_t = max(0.0, min(1.0, (t - 0.30) / 0.42))
                self.boss.update_cutscene(dt_s, deploy_t)
                self.player.aim_at(pygame.mouse.get_pos())
                self.player.ghosts.clear()
                return
            # Время обзора вышло — плавно возвращаем обычное управление и бой
            self._finish_cutscene(now)

        self.base.sync_screen(sw, sh)
        self.fire_rate_buff.update(now)
        self.player.speed = self.build.move_speed * self.player.station_speed_mult

        self._sync_soldiers()
        keys = pygame.key.get_pressed()
        self.player.move(keys, dt_s=1.0 / FPS, now_ms=now)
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
        if self.boss is not None:
            self._update_boss(now, sw, sh)
            self._process_boss_deaths(now)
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
            self._award_xp(total_kills * XP_ASTEROID_KILL)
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
            boss_alive=self.boss is not None and self.boss.hp > 0,
        )

        if self.player.is_dead or self.base.is_destroyed:
            self.bank_storage.save()
            self.state = GAME_OVER
            self.menu.open_game_over(self.score)
            self.audio.start_menu_music()
            return

        if wave_done:
            if self.waves.is_final_wave:
                self._complete_level(now)
            else:
                self._open_upgrade_shop(now)

    def _draw_world(self, target: pygame.Surface, now: int, advance_fx: bool = True) -> None:
        """Рисует игровое поле на указанную поверхность (используется и для камеры кат-сцены)."""
        self.base.sync_screen(*target.get_size())
        self.base.draw(target)
        sw, _ = target.get_size()
        deck_top = self.base.deck_top
        for tx, turret in zip(self._turret_x_positions(len(self.turrets), sw), self.turrets):
            turret.draw(target, tx, deck_top, now)
        for soldier in self.soldiers:
            soldier.draw(target, deck_top, now)
        self.base.draw_front_handrail(target)
        for b in self.bullets:
            b.draw(target)
        self.player.draw(target, now)
        for a in self.asteroids:
            a.draw(target)
        for enemy in self.enemies:
            enemy.draw(target, now)
        if self.boss is not None:
            self.boss.draw(target, now, show_drone_hp=not self._in_cutscene(now))
        for missile in self.missiles:
            missile.draw(target, now)
        for eb in self.enemy_bullets:
            eb.draw(target)
        for buff in self.buffs:
            buff.draw(target)
        if advance_fx:
            self.fx.update_and_draw(target)

    def _draw_boss_hud(self, now: int) -> None:
        if self.boss is None:
            return
        w, _ = self.screen.get_size()
        boss = self.boss
        panel = pygame.Rect(w // 2 - 310, 112, 620, 28)
        draw_panel_surf = pygame.Surface((panel.width, panel.height), pygame.SRCALPHA)
        pygame.draw.rect(draw_panel_surf, (20, 10, 26, 225), draw_panel_surf.get_rect(), border_radius=10)
        pygame.draw.rect(draw_panel_surf, (205, 80, 110), draw_panel_surf.get_rect(), width=2, border_radius=10)
        self.screen.blit(draw_panel_surf, panel.topleft)
        draw_text(self.screen, "ЛИНКОР-ДРЕДНОУТ", (panel.left + 14, panel.centery), 14,
                  (255, 175, 185), bold=True, anchor="midleft", shadow=False)
        draw_text(self.screen, f"{int(boss.hp)} / {boss.max_hp}", (panel.right - 12, panel.centery), 13,
                  (255, 225, 230), bold=True, anchor="midright", shadow=False)
        bar = pygame.Rect(panel.left + 150, panel.top + 8, panel.width - 280, 12)
        pygame.draw.rect(self.screen, (28, 8, 16), bar, border_radius=5)
        ratio = max(0.0, min(1.0, boss.hp / max(1, boss.max_hp)))
        if ratio > 0:
            pygame.draw.rect(self.screen, (225, 55, 80), pygame.Rect(bar.x, bar.y, max(4, round(bar.width * ratio)), bar.height), border_radius=5)

        # Статус защитного поля и подсказка по дронам
        if boss.field_active:
            status = f"Защитное поле НЕПРОБИВАЕМО  •  дронов-генераторов осталось: {boss.drones_left}/2"
            scol = (225, 165, 255)
        else:
            rem_s = int(math.ceil(boss.drone_respawn_remaining_ms(now) / 1000.0))
            if rem_s > 0:
                status = f"Поле снято — бейте линкор! Новые дроны вылетят через {rem_s} с"
            else:
                status = "Поле снято — линкор уязвим! Атакуйте корпус!"
            scol = (125, 245, 165)
        draw_text(self.screen, status, (w // 2, panel.bottom + 3), 12, scol, bold=True, anchor="midtop", shadow=True)
        if now < self.boss_notice_until and self.boss_notice_text:
            # Подсказка внизу над палубой базы — не пересекается с боссом и его полем сверху
            deck_y = self.base.deck_top
            draw_text(self.screen, self.boss_notice_text, (w // 2, deck_y - 46), 15,
                      (255, 225, 150), bold=True, anchor="midtop", shadow=True)

    def _draw_cutscene_camera_and_overlay(self, now: int) -> None:
        w, h = self.screen.get_size()
        t = max(0.0, min(1.0, (now - self.cutscene_start) / BOSS_CUTSCENE_MS))
        k = min(self._smooth01(t / 0.30), self._smooth01((1.0 - t) / 0.30))
        zoom = 1.0 + (BOSS_CUTSCENE_ZOOM - 1.0) * k
        px, py = self.player.rect.center
        bx, by = self.boss.x, self.boss.y
        fx = px + (bx - px) * k
        fy = py + (by - py) * k

        src_w = max(1, round(w / zoom))
        src_h = max(1, round(h / zoom))
        left = max(0, min(w - src_w, round(fx - src_w / 2)))
        top = max(0, min(h - src_h, round(fy - src_h / 2)))
        src_rect = pygame.Rect(left, top, src_w, src_h)
        crop = self.scene_canvas.subsurface(src_rect)
        self.screen.blit(pygame.transform.smoothscale(crop, (w, h)), (0, 0))

        # Кинематографические полосы сверху и снизу (текст живёт в полосах и не закрывает корабль)
        bar_h = round(h * 0.135)
        pygame.draw.rect(self.screen, (2, 4, 10), (0, 0, w, bar_h))
        pygame.draw.rect(self.screen, (2, 4, 10), (0, h - bar_h, w, bar_h))
        pygame.draw.line(self.screen, (160, 45, 65), (0, bar_h), (w, bar_h), 1)
        pygame.draw.line(self.screen, (160, 45, 65), (0, h - bar_h), (w, h - bar_h), 1)

        draw_text(self.screen, "ТРЕВОГА  •  ПРИБЛИЖАЕТСЯ ФЛАГМАНСКИЙ ЛИНКОР ПРОТИВНИКА",
                  (w // 2, bar_h // 2), 20, (255, 125, 125), bold=True, anchor="center", shadow=True)
        draw_text(self.screen, "Пробел / ЛКМ — пропустить",
                  (26, bar_h // 2), 13, (165, 180, 205), anchor="midleft", shadow=False)

        if t < 0.92:
            draw_text(self.screen, "ЛИНКОР-ДРЕДНОУТ", (w // 2, h - bar_h + 10), 28 if h < 800 else 32, family="title", bold=True,
                      gradient=((255, 235, 210), (245, 85, 85)), glow=(180, 35, 45), spacing=2, anchor="midtop")
            draw_text(self.screen, "6 турелей по очереди  •  непробиваемое поле  •  сначала сбейте 2 дронов-генератора!",
                      (w // 2, h - bar_h + 48 if h < 800 else h - bar_h + 54), 14 if h < 800 else 15,
                      (235, 195, 140), bold=True, anchor="midtop", shadow=True)

    def _draw(self) -> None:
        now = pygame.time.get_ticks()

        if self.state == PLAYING and self._in_cutscene(now) and self.boss is not None:
            # Полноценная кат-сцена: рендер в отдельный холст -> обзор камеры к линкору и letterbox
            if self.scene_canvas is None or self.scene_canvas.get_size() != self.screen.get_size():
                self.scene_canvas = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
            self.space_bg.draw(self.scene_canvas, speed_mult=0.6)
            self._draw_world(self.scene_canvas, now, advance_fx=False)
            self._draw_cutscene_camera_and_overlay(now)
            pygame.display.flip()
            return

        self.space_bg.draw(self.screen, speed_mult=1.6 if self.state == PLAYING else 0.35)

        if self.state == GALAXY_MAP:
            self.galaxy_map.draw(
                self.screen, self.bank_storage.bank, DIFFICULTIES[self.menu.difficulty]["label"]
            )
        elif self.state == STATION:
            self.station_ui.draw(self.screen, self.bank_storage)
        elif self.state == MENU:
            self.menu.draw(self.screen, self.bank_storage.bank)
        else:
            # Игровое поле (рисуется и под паузой/магазином)
            self._draw_world(self.screen, now, advance_fx=(self.state == PLAYING))

            self._draw_boss_hud(now)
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
            if self.state == PLAYING and now < self.level_up_notice_until:
                draw_text(self.screen, self.level_up_notice_text, (self.screen.get_width() // 2, 206),
                          22, (195, 155, 255), bold=True, anchor="midtop", shadow=True)

            if self.state == PLAYING:
                cursor_tex = get_texture("ui/cursor.png")
                if cursor_tex is not None:
                    self.screen.blit(cursor_tex, cursor_tex.get_rect(center=pygame.mouse.get_pos()))
                else:
                    pygame.draw.circle(self.screen, (190, 225, 255), pygame.mouse.get_pos(), 10, 2)
                    pygame.draw.circle(self.screen, (120, 190, 255), pygame.mouse.get_pos(), 3)

            if self.state in (PAUSED, GAME_OVER, LEVEL_COMPLETE):
                self.menu.draw(self.screen, self.bank_storage.bank)
            elif self.state == UPGRADE:
                self.shop.draw(
                    self.screen, self.credits, self.bank_storage.bank, self.build, self.shop_note,
                    base_hp=self.base.hp, base_max_hp=self.base.max_hp,
                )

        # Короткий импульс тряски экрана при рывке — физический отклик тяги
        if self.state == PLAYING and now < self.shake_until and CAMERA_SHAKE_DASH_PX > 0:
            fade = max(0.0, min(1.0, (self.shake_until - now) / 140.0))
            amp = CAMERA_SHAKE_DASH_PX * fade
            dx = round(math.sin(now * 0.11) * amp)
            dy = round(math.cos(now * 0.17) * amp)
            if dx or dy:
                frame_snapshot = self.screen.copy()
                self.screen.fill((2, 4, 10))
                self.screen.blit(frame_snapshot, (dx, dy))

        pygame.display.flip()


def main() -> None:
    apply_windows_app_identity()
    game = Game()
    try:
        game.run()
    except KeyboardInterrupt:
        game._shutdown()
