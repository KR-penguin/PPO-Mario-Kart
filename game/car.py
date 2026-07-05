# game/car.py
"""Car: 위치/속도/각도와 운동 물리. 충돌은 외부(Env+Collision)에서 처리."""
import math

from config.physics import (
    MAX_SPEED, MIN_SPEED, FRICTION,
    ACCEL_PER_INPUT,
    STEER_DEG_PER_INPUT_MOVING, STEER_DEG_PER_INPUT_STOPPED,
    STEER_MIN_SPEED_FACTOR,
)
from config.game import (
    RAY_COUNT, MAX_RAY_LEN, RAY_SPREAD,
)


class Car:
    """차 물리. spawn 좌표는 외부(env)가 설정 — Track 의 lap line center 기반."""
    def __init__(self):
        self.reset()

    def reset(self):
        # 내부 상태만 초기화. 위치/각도는 env.reset 이 직접 설정.
        self.x = 0.0
        self.y = 0.0
        self.angle = 0.0
        self.speed = 0.0
        self.prev_x = 0.0
        self.prev_y = 0.0
        self.last_steering = 0.0   # 드리프트 자국 판정용 캐시
        # 워프 보간 — A→B 사이 N frame 동안 부드럽게 이동, collision 무시.
        # warp_immunity > 0 인 동안 활성. 0 이면 정상.
        self.warp_immunity = 0
        self.warp_total_frames = 0
        self.warp_from_x = 0.0
        self.warp_from_y = 0.0
        self.warp_to_x = 0.0
        self.warp_to_y = 0.0
        # 워프 종료 직후 cooldown — pad cluster 가 가까우면 도착 위치가 다시 A 로
        # 잡혀 무한 루프 (SFX 반복) 가능. cooldown 동안은 pad 검사 자체 skip.
        self.warp_cooldown = 0

    def update(self, steering: float, accel: float):
        """입력을 받아 한 프레임 물리 시뮬레이션. 충돌 처리 X."""
        self.prev_x = self.x
        self.prev_y = self.y
        self.last_steering = float(steering)

        # 가속/감속
        self.speed *= FRICTION
        self.speed += accel * ACCEL_PER_INPUT
        self.speed = max(MIN_SPEED, min(self.speed, MAX_SPEED))

        # 회전: 이동 중에는 |speed|/MAX_SPEED 비례(최소 보장), 정지 시 고정값.
        # abs() 라서 후진 시도 핸들 방향이 일관 (signed 일 때 반전 문제 회피).
        if abs(self.speed) > 0.1:
            factor = max(STEER_MIN_SPEED_FACTOR, abs(self.speed) / MAX_SPEED)
            self.angle += steering * STEER_DEG_PER_INPUT_MOVING * factor
        else:
            self.angle += steering * STEER_DEG_PER_INPUT_STOPPED
        self.angle %= 360

        # 이동 (충돌 처리 전. Env 가 collision 슬라이드 적용)
        rad = math.radians(self.angle)
        self.x += math.cos(rad) * self.speed
        self.y -= math.sin(rad) * self.speed

    def get_sensor_data(self, track):
        """레이캐스트로 벽까지 거리. 0~1 정규화."""
        distances = []
        start_angle = self.angle - (RAY_SPREAD / 2)
        step = RAY_SPREAD / (RAY_COUNT - 1) if RAY_COUNT > 1 else 0
        for i in range(RAY_COUNT):
            angle_rad = math.radians(start_angle + (i * step))
            dist = 0
            while dist < MAX_RAY_LEN:
                dist += 5
                cx = self.x + math.cos(angle_rad) * dist
                cy = self.y - math.sin(angle_rad) * dist
                if track.is_off_track(cx, cy):
                    break
            distances.append(dist / MAX_RAY_LEN)
        return distances
