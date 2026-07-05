# config/physics.py
"""차 운동 / 충돌 / stuck 관련 상수."""

MAX_SPEED = 10.5
MIN_SPEED = -2.5
FRICTION = 0.95
MAX_FRAMES = 4500          # 에피소드 상한 (75초 @ 60fps)

# 입력 → 가속/회전 변환
ACCEL_PER_INPUT = 1.0
STEER_DEG_PER_INPUT_MOVING  = 3.75
STEER_DEG_PER_INPUT_STOPPED = 2.25
STEER_MIN_SPEED_FACTOR = 0.5

# Stuck detector (현재는 비활성, 추후 다시 켤 때 사용)
STUCK_WINDOW = 60
STUCK_MIN_SPREAD = 5.0
