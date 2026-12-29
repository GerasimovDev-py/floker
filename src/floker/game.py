"""Основной игровой цикл, состояния меню и координация сущностей."""

import pygame

from .audio import SoundManager
from .constants import BLACK, DIFFICULTIES, FPS, GRAY, HEIGHT, RESOLUTIONS, TITLE, WIDTH
from .entities import Asteroid, Base, Buff, Bullet, FireRateBuff, Player
from .systems import (
    WaveManager,
    check_player_hit,
    collect_buffs,
    handle_bullet_hits,
    spawn_buffs,
)
from .ui import Hud, Menu

MENU = "menu"
PLAYING = "playing"
PAUSED = "paused"
GAME_OVER = "game_over"


class Game:
    def __init__(self) -> None:
        pygame.mixer.pre_init(22050, -16, 2, 512)
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()

        self.hud = Hud()
        self.audio = SoundManager()
        self.menu = Menu(on_ui_sound=self.audio.play_ui_click)
        self.audio.set_sfx_volume(self.menu.sfx_volume / 100)
        self.audio.set_music_volume(self.menu.music_volume / 100)
        self.audio.start_menu_music()

        self.state = MENU
        self.player = Player()
        self.bullets: list[Bullet] = []
        self.asteroids: list[Asteroid] = []
        self.buffs: list[Buff] = []
        self.fire_rate_buff = FireRateBuff()
        self.base = Base()
        self.waves = WaveManager()

        self.last_shot = 0
        self.paused_at = 0
        self.score = 0
        self.running = True

    def run(self) -> None:
        while self.running:
            self.clock.tick(FPS)
            self._handle_events()
            if self.state == PLAYING:
                self._update()
            self._draw()
        pygame.quit()

    def _start_game(self) -> None:
        self.player = Player()
        self.bullets.clear()
        self.asteroids.clear()
        self.buffs.clear()
        self.fire_rate_buff = FireRateBuff()
        self.base = Base()
        now = pygame.time.get_ticks()
        self.waves.reset(now)
        self.score = 0
        self.last_shot = now - self.fire_rate_buff.shoot_delay
        self.state = PLAYING
        self.audio.pause_music()

    def _pause_game(self) -> None:
        self.paused_at = pygame.time.get_ticks()
        self.state = PAUSED
        self.menu.open_pause()
        self.audio.start_menu_music()

    def _resume_game(self) -> None:
        now = pygame.time.get_ticks()
        self.fire_rate_buff.shift_time(now - self.paused_at)
        self.waves.shift_time(now - self.paused_at)
        self.last_shot += now - self.paused_at
        self.state = PLAYING
        self.audio.pause_music()

    def _go_to_main_menu(self) -> None:
        self.state = MENU
        self.menu.open_main()
        self.audio.start_menu_music()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                continue

            if self.state == PLAYING:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self._pause_game()
                continue

            action = self.menu.handle_event(event)
            if action in ("start", "restart"):
                self._start_game()
            elif action == "resume":
                self._resume_game()
            elif action == "main_menu":
                self._go_to_main_menu()
            elif action == "resolution_changed":
                self._apply_resolution()
            elif action == "sfx_volume_changed":
                self.audio.set_sfx_volume(self.menu.sfx_volume / 100)
                self.audio.play_shoot()  # сразу слышно выбранную громкость
            elif action == "music_volume_changed":
                self.audio.set_music_volume(self.menu.music_volume / 100)
            elif action == "quit":
                self.running = False

    def _apply_resolution(self) -> None:
        size = RESOLUTIONS[self.menu.resolution_index]
        self.screen = pygame.display.set_mode(size)
        sw, sh = size
        self.base.sync_screen(sw, sh)

    def _update(self) -> None:
        now = pygame.time.get_ticks()
        sw, sh = self.screen.get_size()
        self.base.sync_screen(sw, sh)
        self.fire_rate_buff.update(now)

        keys = pygame.key.get_pressed()
        self.player.move(keys)
        mouse_target = pygame.mouse.get_pos()
        self.player.aim_at(mouse_target)

        # Падающие бонусы: движение, удаление за экраном и подбор стаков
        for buff in self.buffs[:]:
            buff.update()
            if buff.is_offscreen(sh):
                self.buffs.remove(buff)
        collected = collect_buffs(self.player, self.buffs)
        if collected:
            for _ in range(collected):
                self.fire_rate_buff.add_stack(now)
            self.audio.play_buff()

        # Пули и стрельба в сторону курсора с учётом стаков скорострельности
        for b in self.bullets[:]:
            b.update()
            if b.is_offscreen(sw, sh):
                self.bullets.remove(b)

        shooting = pygame.mouse.get_pressed()[0] or keys[pygame.K_SPACE]
        if shooting and now - self.last_shot > self.fire_rate_buff.shoot_delay:
            direction = self.player.shoot_direction(mouse_target)
            self.bullets.append(
                Bullet(self.player.rect.centerx, self.player.rect.centery, direction)
            )
            self.last_shot = now
            self.audio.play_shoot()

        # Астероиды и бонусы (параметры зависят от выбранной сложности)
        diff = DIFFICULTIES[self.menu.difficulty]
        spawn_buffs(self.buffs)
        base_hits = 0
        for a in self.asteroids[:]:
            a.update()
            if a.rect.top > sh - self.base.height:
                # Пропущенный астероид достиг базы и наносит ей урон
                self.asteroids.remove(a)
                self.base.take_damage()
                base_hits += 1
        if base_hits:
            self.audio.play_explosion()

        # Сбитые астероиды идут в счёт и в зачёт текущей волны
        kills = handle_bullet_hits(self.bullets, self.asteroids)
        self.score += kills * 10
        self.waves.register_kills(kills)
        if kills:
            self.audio.play_explosion()

        self.waves.update(
            now, self.asteroids, diff["asteroid_speed"], diff["spawn_interval_ms"]
        )

        if check_player_hit(self.player, self.asteroids) or self.base.is_destroyed:
            self.state = GAME_OVER
            self.menu.open_game_over(self.score)
            self.audio.start_menu_music()

    def _draw(self) -> None:
        self.screen.fill(BLACK)

        if self.state != MENU:
            self.base.sync_screen(*self.screen.get_size())
            self.base.draw(self.screen)
            self.player.draw(self.screen)
            for b in self.bullets:
                b.draw(self.screen)
            for a in self.asteroids:
                a.draw(self.screen)
            for buff in self.buffs:
                buff.draw(self.screen)
            self.hud.draw(
                self.screen, self.score, self.fire_rate_buff.stacks, self.waves, pygame.time.get_ticks()
            )
            if self.state == PLAYING:
                pygame.draw.circle(self.screen, GRAY, pygame.mouse.get_pos(), 10, 1)

        if self.state != PLAYING:
            self.menu.draw(self.screen)

        pygame.display.flip()


def main() -> None:
    Game().run()
