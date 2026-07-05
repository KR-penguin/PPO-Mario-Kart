# game/observation.py
"""Observation builder — RacingEnv 의 _get_obs 를 함수로 분리.

shape = 4 basic + RAY_COUNT sensors + 3 next-waypoint info + 1 forward_alignment + 1 cp_progress
      = 14 (RAY_COUNT=5 일 때).
값 범위: x/y/angle/speed/dist/cp_progress 0~1, sin/cos/forward_alignment -1~1.

3 슬롯 "waypoint info" 는 **다음 통과해야 할 waypoint** (= 다음 CP, 다 통과 후엔 lap line)
의 거리 + 상대 방향. 이전엔 항상 lap line center 였는데, 그러면 spawn 직후 차가 정방향
출발이라도 obs 의 "target" 이 *뒤쪽* (lap line) 을 가리켜서 정책이 혼란 → 역주행 빈발.
다음 waypoint 로 두면 항상 차의 진행 방향과 일치하는 obs.
"""
import math
import numpy as np

from config.physics import MAX_SPEED
from config.game import RAY_COUNT, START_ANGLE   # noqa: F401  (shape 산정용 + 정방향 기본값)


def build(car, track, cp_progress: float = 0.0, start_angle: float | None = None,
          next_waypoint: tuple | None = None) -> np.ndarray:
    """observation 벡터 한 번 생성.

    Args:
      cp_progress : 이번 lap 의 체크포인트 진행도 (0~1). env 가 계산해서 전달.
      start_angle : 맵의 정방향 (deg). None 이면 config 의 START_ANGLE 사용 (기존 호환).
      next_waypoint: 차가 다음으로 향해야 할 좌표 (x, y). None 이면 track.goal_center
        fallback (legacy). env 가 cps_hit 에 따라 다음 cp 또는 goal 로 결정.
    """
    if start_angle is None:
        start_angle = START_ANGLE
    fwd_rad = math.radians(start_angle)
    forward_dir = (math.cos(fwd_rad), -math.sin(fwd_rad))
    basic = [
        car.x / track.width,
        car.y / track.height,
        car.angle / 360.0,
        car.speed / MAX_SPEED,
    ]
    sensors = car.get_sensor_data(track)

    # 다음 waypoint 의 거리 + 차 좌표계 기준 상대 각 (sin/cos 분리).
    if next_waypoint is None:
        wx, wy = track.goal_center
    else:
        wx, wy = next_waypoint
    dx = wx - car.x
    dy = wy - car.y
    dist = math.hypot(dx, dy)
    max_dist = math.hypot(track.width, track.height)
    target_world_angle = math.degrees(math.atan2(-dy, dx))
    rel_rad = math.radians(target_world_angle - car.angle)

    waypoint_info = [
        min(1.0, dist / max_dist),
        math.sin(rel_rad),
        math.cos(rel_rad),
    ]

    # 정방향 일치도 — 차의 진행방향과 맵 정방향의 dot product.
    # +1: 완전 정방향, 0: 수직, -1: 역방향. AI 가 자신이 정방향인지 직접 인지.
    cur_rad = math.radians(car.angle)
    cur_dir = (math.cos(cur_rad), -math.sin(cur_rad))
    forward_alignment = cur_dir[0] * forward_dir[0] + cur_dir[1] * forward_dir[1]

    return np.array(
        basic + sensors + waypoint_info + [forward_alignment, cp_progress],
        dtype=np.float32,
    )
