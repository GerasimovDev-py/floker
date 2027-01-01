"""Назначение клавиш управления: настраиваемые клавиши и кнопки мыши с сохранением в профиль."""

from __future__ import annotations

import pygame

# Кнопки мыши кодируем отрицательными числами, чтобы хранить их в одном списке с клавишами клавиатуры
MOUSE_LABELS = {-1: "ЛКМ", -2: "СКМ", -3: "ПКМ"}

# Секции в порядке отображения на экране «Назначение клавиш» (левая колонка — бой, правая — магазин)
KEYBIND_SECTIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Корабль и бой",
        (
            "move_up",
            "move_down",
            "move_left",
            "move_right",
            "shoot",
            "dash",
            "pause",
        ),
    ),
    (
        "Магазин",
        (
            "buy_1",
            "buy_2",
            "buy_3",
            "reroll",
            "save_cards",
            "bank",
            "next_wave",
        ),
    ),
)

ACTION_ORDER: tuple[str, ...] = tuple(a for _, actions in KEYBIND_SECTIONS for a in actions)

ACTION_TITLES: dict[str, str] = {
    "move_up": "Движение вверх",
    "move_down": "Движение вниз",
    "move_left": "Движение влево",
    "move_right": "Движение вправо",
    "shoot": "Огонь",
    "dash": "Рывок (дэш)",
    "pause": "Пауза",
    "buy_1": "Купить карту 1",
    "buy_2": "Купить карту 2",
    "buy_3": "Купить карту 3",
    "reroll": "Реролл карт",
    "save_cards": "Сохранить карты",
    "bank": "Перевод в банк",
    "next_wave": "Следующая волна",
}

DEFAULT_KEYBINDS: dict[str, list[int]] = {
    "move_up": [pygame.K_w, pygame.K_UP],
    "move_down": [pygame.K_s, pygame.K_DOWN],
    "move_left": [pygame.K_a, pygame.K_LEFT],
    "move_right": [pygame.K_d, pygame.K_RIGHT],
    "shoot": [-1, pygame.K_SPACE],
    "dash": [pygame.K_LSHIFT, pygame.K_RSHIFT],
    "pause": [pygame.K_ESCAPE],
    "buy_1": [pygame.K_1, pygame.K_KP1],
    "buy_2": [pygame.K_2, pygame.K_KP2],
    "buy_3": [pygame.K_3, pygame.K_KP3],
    "reroll": [pygame.K_r],
    "save_cards": [pygame.K_s],
    "bank": [pygame.K_b],
    "next_wave": [pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_ESCAPE],
}

# Конфликты разрешаем внутри одного контекста: S в бою (вниз) и S в магазине (сохранить) друг другу не мешают
_ACTION_GROUP: dict[str, str] = {}
for _gname, _acts in KEYBIND_SECTIONS:
    for _a in _acts:
        _ACTION_GROUP[_a] = _gname

_KEY_LABEL_OVERRIDES: dict[int, str] = {
    **{getattr(pygame, f"K_KP{i}"): f"Num {i}" for i in range(10) if hasattr(pygame, f"K_KP{i}")},
    pygame.K_SPACE: "Пробел",
    pygame.K_ESCAPE: "Esc",
    pygame.K_RETURN: "Enter",
    pygame.K_KP_ENTER: "Enter",
    pygame.K_LSHIFT: "LShift",
    pygame.K_RSHIFT: "RShift",
    pygame.K_LCTRL: "LCtrl",
    pygame.K_RCTRL: "RCtrl",
    pygame.K_LALT: "LAlt",
    pygame.K_RALT: "RAlt",
    pygame.K_UP: "↑",
    pygame.K_DOWN: "↓",
    pygame.K_LEFT: "←",
    pygame.K_RIGHT: "→",
    pygame.K_TAB: "Tab",
    pygame.K_BACKSPACE: "Backspace",
    pygame.K_DELETE: "Del",
    pygame.K_INSERT: "Ins",
    pygame.K_HOME: "Home",
    pygame.K_END: "End",
    pygame.K_PAGEUP: "PgUp",
    pygame.K_PAGEDOWN: "PgDn",
    pygame.K_CAPSLOCK: "CapsLock",
}

def key_label(code: int) -> str:
    """Короткое понятное название клавиши или кнопки мыши для интерфейса."""
    if code in MOUSE_LABELS:
        return MOUSE_LABELS[code]
    if code in _KEY_LABEL_OVERRIDES:
        return _KEY_LABEL_OVERRIDES[code]
    try:
        name = pygame.key.name(code)
    except (TypeError, ValueError):
        return str(code)
    if not name:
        return str(code)
    if len(name) == 1:
        return name.upper()
    return name


def _valid_key_code(code) -> bool:
    """Код допустим, если это кнопка мыши (-1..-3) или клавиша, известная SDL2/pygame (любые K_*)."""
    if not isinstance(code, int) or isinstance(code, bool):
        return False
    if code in (-3, -2, -1):
        return True
    if code <= 0:
        return False
    try:
        return bool(pygame.key.name(code))
    except (TypeError, ValueError, pygame.error):
        return False


def clean_keybinds(raw) -> dict[str, list[int]]:
    """Проверяет сохранённые назначения: неизвестные поля убирает, битые списки заменяет умолчаниями."""
    clean = {a: list(keys) for a, keys in DEFAULT_KEYBINDS.items()}
    if isinstance(raw, dict):
        for action in ACTION_ORDER:
            val = raw.get(action)
            if not isinstance(val, list):
                continue
            codes: list[int] = []
            for c in val:
                if _valid_key_code(c) and c not in codes:
                    codes.append(c)
            if codes:
                clean[action] = codes[:3]
    return clean


class KeyBindings:
    """Живой набор назначений клавиш текущего сеанса (сохраняется через BankStorage)."""

    def __init__(self, saved: dict[str, list[int]] | None = None) -> None:
        self.bindings: dict[str, list[int]] = clean_keybinds(saved)

    def as_dict(self) -> dict[str, list[int]]:
        return {a: list(self.bindings[a]) for a in ACTION_ORDER}

    def keys_for(self, action: str) -> list[int]:
        return list(self.bindings.get(action, DEFAULT_KEYBINDS.get(action, [])))

    def bind(self, action: str, key_code: int) -> None:
        """Назначает клавишу/кнопку мыши на действие; конфликт внутри группы разрешается переносом ключа."""
        if action not in self.bindings or not _valid_key_code(key_code):
            return
        group = _ACTION_GROUP.get(action)
        old_primary = self.bindings[action][0] if self.bindings[action] else key_code
        for other in ACTION_ORDER:
            if other == action or _ACTION_GROUP.get(other) != group:
                continue
            if key_code in self.bindings[other]:
                if len(self.bindings[other]) > 1:
                    self.bindings[other] = [k for k in self.bindings[other] if k != key_code]
                else:
                    self.bindings[other] = [old_primary]
        self.bindings[action] = [key_code]

    def reset_defaults(self) -> None:
        self.bindings = {a: list(keys) for a, keys in DEFAULT_KEYBINDS.items()}

    def is_pressed(self, action: str, keys=None, mouse_pressed=None) -> bool:
        """Проверяет, зажато ли хотя бы одно назначение действия сейчас (клавиатура и/или мышь)."""
        codes = self.bindings.get(action, ())
        need_mouse = mouse_pressed is None and any(c < 0 for c in codes)
        if need_mouse:
            try:
                mouse_pressed = pygame.mouse.get_pressed()
            except pygame.error:
                mouse_pressed = None
        for code in codes:
            if code < 0:
                if mouse_pressed is not None:
                    idx = -code - 1
                    if 0 <= idx < len(mouse_pressed) and mouse_pressed[idx]:
                        return True
            elif keys is not None:
                try:
                    if keys[code]:
                        return True
                except (IndexError, KeyError, TypeError):
                    continue
        return False

    def matches_event(self, action: str, event: pygame.event.Event) -> bool:
        """Совпадает ли событие нажатия клавиши или кнопки мыши с назначением действия."""
        codes = self.bindings.get(action, ())
        if event.type == pygame.KEYDOWN:
            return event.key in codes
        if event.type == pygame.MOUSEBUTTONDOWN:
            return (-event.button) in codes
        return False

    def label(self, action: str, sep: str = " / ", max_items: int = 3) -> str:
        codes = self.bindings.get(action, ())
        labels: list[str] = []
        for c in codes:
            lbl = key_label(c)
            if lbl not in labels:
                labels.append(lbl)
            if len(labels) >= max_items:
                break
        return sep.join(labels) if labels else "—"
