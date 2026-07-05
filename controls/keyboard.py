# controls/keyboard.py
"""키보드 입력 — 방향키 + R."""
import pygame
import numpy as np


class KeyboardInput:
    def get_action(self) -> np.ndarray:
        action = np.array([0.0, 0.0], dtype=np.float32)
        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT]:  action[0] = 1.0
        if keys[pygame.K_RIGHT]: action[0] = -1.0
        if keys[pygame.K_UP]:    action[1] = 1.0
        if keys[pygame.K_DOWN]:  action[1] = -1.0
        return action

    def is_reset_pressed(self) -> bool:
        return bool(pygame.key.get_pressed()[pygame.K_r])
