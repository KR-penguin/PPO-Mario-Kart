# rendering/effects.py
"""렌더링 효과 — SkidMarks (드리프트 자국).
순수 시각 효과. 학습/물리 영향 없음. 학습 모드 (render 안 부름) 는 메모리 0.
"""
import math
from collections import deque
from typing import Tuple

import pygame

from config.physics import MAX_SPEED
from config.ui import DRIFT_INTENSITY, SKIDMARK_MAX
from config.game import CAR_WIDTH, CAR_HEIGHT


SkidPoint = Tuple[float, float, float, float]   # (x, y, fx, fy)

_SKID_SEG_LEN = max(6, CAR_WIDTH // 7)
_SKID_WIDTH   = max(3, CAR_HEIGHT // 8)
_SKID_COLOR = (5, 5, 5)

_BACK_OFFSET = CAR_WIDTH * 0.375
_SIDE_OFFSET = CAR_HEIGHT * 0.4


class SkidMarks:
    def __init__(self, max_points: int = SKIDMARK_MAX):
        self._points: deque = deque(maxlen=max_points)

    def maybe_add(self, car):
        slip = abs(getattr(car, "last_steering", 0.0)) * (abs(car.speed) / MAX_SPEED + 1e-6)
        if slip <= DRIFT_INTENSITY:
            return
        rad = math.radians(car.angle)
        fx, fy = math.cos(rad), -math.sin(rad)
        lx, ly = math.cos(rad + math.pi / 2), -math.sin(rad + math.pi / 2)
        back_x = car.x - fx * _BACK_OFFSET
        back_y = car.y - fy * _BACK_OFFSET
        self._points.append((back_x + lx * _SIDE_OFFSET, back_y + ly * _SIDE_OFFSET, fx, fy))
        self._points.append((back_x - lx * _SIDE_OFFSET, back_y - ly * _SIDE_OFFSET, fx, fy))

    def draw(self, screen: pygame.Surface, camera, screen_w: int, screen_h: int):
        if not self._points:
            return
        for px, py, fx, fy in self._points:
            sx_f, sy_f = camera.point(px, py)
            sx = int(sx_f)
            sy = int(sy_f)
            if not (0 <= sx < screen_w and 0 <= sy < screen_h):
                continue
            # 회전 카메라에서는 forward 벡터도 함께 회전.
            rfx, rfy = camera.vec(fx, fy)
            ex = int(sx - rfx * _SKID_SEG_LEN)
            ey = int(sy - rfy * _SKID_SEG_LEN)
            pygame.draw.line(screen, _SKID_COLOR, (sx, sy), (ex, ey), _SKID_WIDTH)

    def clear(self):
        self._points.clear()
