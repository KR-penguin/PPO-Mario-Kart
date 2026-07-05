# game/observation.py
"""Observation builder — RacingEnv 의 _get_obs 를 함수로 분리.

shape = (4 basic + RAY_COUNT sensors + 3 goal info) = 12 (RAY_COUNT=5 일 때).
값 범위: 대부분 0~1. sin/cos 만 -1~1.
"""
import math
import numpy as np

from config.physics import MAX_SPEED
from config.game import RAY_COUNT   # noqa: F401  (shape 산정에 외부에서 참조될 수 있음)


def build(car, track) -> np.ndarray:
    """observation 벡터 한 번 생성."""
    basic = [
        car.x / track.width,
        car.y / track.height,
        car.angle / 360.0,
        car.speed / MAX_SPEED,
    ]
    sensors = car.get_sensor_data(track)

    # 골 정보 — 차 좌표계 기준 상대각 (sin/cos 분리로 wrap-around 회피).
    gx, gy = track.goal_center
    dx = gx - car.x
    dy = gy - car.y
    dist = math.hypot(dx, dy)
    max_dist = math.hypot(track.width, track.height)
    target_world_angle = math.degrees(math.atan2(-dy, dx))  # pygame y 축은 아래로 +
    rel_rad = math.radians(target_world_angle - car.angle)

    goal = [
        min(1.0, dist / max_dist),
        math.sin(rel_rad),
        math.cos(rel_rad),
    ]

    return np.array(basic + sensors + goal, dtype=np.float32)
