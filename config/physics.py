# config/physics.py
"""차 운동 / 충돌 / stuck 관련 상수."""

MAX_SPEED = 10.5
MIN_SPEED = -2.5
FRICTION = 0.95
# 에피소드 상한. 4500 frame ≈ 75초 @ 60fps — 한 lap (~70초) 안에 못 끝내면 truncate.
# 이전 10000 은 "끝까지 못 가도 OK" 라서 정책이 떠돌이로 수렴함. 4500 으로 줄이면
# "lap 안 채우면 손해" 신호가 강해짐.
MAX_FRAMES = 4500

# 입력 → 가속/회전 변환
ACCEL_PER_INPUT = 1.0
STEER_DEG_PER_INPUT_MOVING  = 3.75
STEER_DEG_PER_INPUT_STOPPED = 2.25
STEER_MIN_SPEED_FACTOR = 0.5

# Stuck detector (현재는 비활성, 추후 다시 켤 때 사용)
STUCK_WINDOW = 60
STUCK_MIN_SPREAD = 5.0
