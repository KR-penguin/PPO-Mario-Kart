# config/game.py
"""게임 규칙 / 출발점 / 차 크기 / 센서."""

# 5 → 3 으로 축소.
# 학습 환경 MAX_FRAMES=4500 + 1 lap ~1170 frame → 5 lap (5850f) 은 한 episode 안에
# 불가능했음 → FinishBonus 신호 0회 → 정책이 "1 lap 후" 행동을 거의 학습 못 함.
# 3 lap (3510f) 은 4500f 안에 가능 → finish 보상 학습됨 → lap 여러 번 도는 패턴 정상화.
LAPS_TO_WIN = 3
N_CHECKPOINTS = 3   # 트랙당 체크포인트 수. lap 인정 위해 한 바퀴에 모두 통과해야 함.

# Competition AI 의 race timeout. 이 frame 안에 LAPS_TO_WIN 못 끝내면 ai_env reset.
# (MAX_FRAMES 4500 은 학습 환경의 truncated 시점이지만, competition 의 AI 는 더 여유)
AI_RACE_TIMEOUT_FRAMES = 10000   # 10000 frame ≈ 167초 @ 60fps

# 차 sprite (시각만 — 충돌은 중심점)
CAR_WIDTH = 80
CAR_HEIGHT = 40

# 출발 방향 — 무조건 위쪽 (pygame y minus). 트랙 정방향이 위로 고정.
# 출발점 좌표는 track.png 의 초록 lap line 중심에서 자동 검출 (Track.goal_center).
START_ANGLE = 90.0   # 0=+x, 90=-y, 180=-x, 270=+y

# 레이캐스트 센서
RAY_COUNT = 5
MAX_RAY_LEN = 250
RAY_SPREAD = 90      # 정면 ±45° 부채꼴
