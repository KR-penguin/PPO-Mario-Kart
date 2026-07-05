# controls/hybrid.py
"""HybridInput — 키보드 + 게임패드 통합.
- get_action(): 매 frame 두 입력의 절댓값 큰 쪽 채택
- nav_*() edge-detect: 매 frame update_nav_state() 호출 필수
- rumble(): 게임패드만, 없으면 무동작
"""
import pygame
import numpy as np

from controls.keyboard import KeyboardInput
from controls.gamepad import GamepadInput
from controls.nav_mapping import NAV_KEYS, read_keyboard, read_gamepad


class HybridInput:
    def __init__(self):
        self.keyboard = KeyboardInput()
        self.gamepad = None
        try:
            self.gamepad = GamepadInput(0)
            print(f"[gamepad] 연결됨: {self.gamepad.name}")
        except IndexError:
            print("[gamepad] 없음 — 키보드만 사용")
        except pygame.error as e:
            print(f"[gamepad] 초기화 실패: {e} — 키보드만 사용")

        self._prev_nav = {k: False for k in NAV_KEYS}
        self._cur_nav = dict(self._prev_nav)

    # ---------- 운전 ----------
    def get_action(self) -> np.ndarray:
        kb = self.keyboard.get_action()
        if self.gamepad is None:
            return kb
        gp = self.gamepad.get_action()
        out = np.array([0.0, 0.0], dtype=np.float32)
        out[0] = gp[0] if abs(gp[0]) >= abs(kb[0]) else kb[0]
        out[1] = gp[1] if abs(gp[1]) >= abs(kb[1]) else kb[1]
        return out

    def is_reset_pressed(self) -> bool:
        if self.keyboard.is_reset_pressed():
            return True
        if self.gamepad is not None and self.gamepad.is_reset_pressed():
            return True
        return False

    def rumble(self, low: float = 0.6, high: float = 0.8, duration_ms: int = 180):
        if self.gamepad is not None:
            self.gamepad.rumble(low, high, duration_ms)

    # ---------- 메뉴 네비 ----------
    def update_nav_state(self):
        """매 프레임 시작 시 호출 — edge detection 기준."""
        self._prev_nav = self._cur_nav
        kb = read_keyboard()
        gp = read_gamepad(self.gamepad.joy if self.gamepad else None)
        self._cur_nav = {k: (kb[k] or gp[k]) for k in NAV_KEYS}

    def _edge(self, key: str) -> bool:
        return self._cur_nav[key] and not self._prev_nav[key]

    def nav_up(self) -> bool:     return self._edge("up")
    def nav_down(self) -> bool:   return self._edge("down")
    def nav_left(self) -> bool:   return self._edge("left")
    def nav_right(self) -> bool:  return self._edge("right")
    def nav_confirm(self) -> bool: return self._edge("confirm")
    def nav_cancel(self) -> bool:  return self._edge("cancel")
    def is_pause_pressed(self) -> bool: return self._edge("pause")
