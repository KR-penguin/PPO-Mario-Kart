# config/game.py
"""게임 규칙 / 출발점 / 차 크기 / 센서."""

LAPS_TO_WIN = 5

# 차 sprite (시각만 — 충돌은 중심점)
CAR_WIDTH = 80
CAR_HEIGHT = 40

# 출발점 (원형 트랙의 lap line 정중앙, 위쪽을 보고 시작)
START_X = 405.0
START_Y = 1122.0
START_ANGLE = 90.0   # +y minus (pygame 위쪽). 0=+x, 90=-y, 180=-x, 270=+y

# 레이캐스트 센서
RAY_COUNT = 5
MAX_RAY_LEN = 250
RAY_SPREAD = 90      # 정면 ±45° 부채꼴
