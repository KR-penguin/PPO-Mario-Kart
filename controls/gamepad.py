# controls/gamepad.py
"""Xbox 4세대 (One/Series) 컨트롤러 — pygame.joystick.

SDL2 매핑:
  axis 0: Left stick X         → steering (부호 반전: LX 좌 음수 → 좌회전 +)
  axis 5: Right trigger (RT)   → accel (전진)
  axis 4: Left trigger (LT)    → brake/후진
  button 0: A
  button 1: B                  → reset (competition)
  button 7: Start              → pause (menu.py 에서 처리)
"""
import pygame
import numpy as np

from config.ui import GAMEPAD_DEADZONE


def _deadzone(v: float, dz: float = GAMEPAD_DEADZONE) -> float:
    return 0.0 if abs(v) < dz else v


class GamepadInput:
    def __init__(self, joystick_index: int = 0):
        if not pygame.get_init():
            pygame.init()
        if not pygame.joystick.get_init():
            pygame.joystick.init()
        if pygame.joystick.get_count() <= joystick_index:
            raise IndexError(f"joystick {joystick_index} 미연결")
        self.joy = pygame.joystick.Joystick(joystick_index)
        self.joy.init()
        self.name = self.joy.get_name()

    def _axis(self, idx: int) -> float:
        try:
            return _deadzone(self.joy.get_axis(idx))
        except (pygame.error, IndexError):
            return 0.0

    def _trigger(self, idx: int) -> float:
        """SDL2: 미사용 -1, 완전 +1. → 0..1 정규화."""
        try:
            raw = self.joy.get_axis(idx)
        except (pygame.error, IndexError):
            return 0.0
        norm = (raw + 1.0) * 0.5
        return 0.0 if norm < GAMEPAD_DEADZONE else norm

    def _button(self, idx: int) -> bool:
        try:
            return bool(self.joy.get_button(idx))
        except (pygame.error, IndexError):
            return False

    def get_action(self) -> np.ndarray:
        steer = -self._axis(0)
        accel = self._trigger(5) - self._trigger(4)
        return np.array([_deadzone(steer), _deadzone(accel)], dtype=np.float32)

    def is_reset_pressed(self) -> bool:
        return self._button(1)

    def rumble(self, low: float = 0.6, high: float = 0.8, duration_ms: int = 180):
        try:
            self.joy.rumble(low, high, duration_ms)
        except (pygame.error, AttributeError):
            pass
