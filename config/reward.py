# config/reward.py
"""보상 가중치 — RewardCalculator 에서 참조."""

REWARD_FORWARD_SPEED    = 1.0
REWARD_BACKWARD_PENALTY = 1.0      # speed<0 시 |speed|/MAX_SPEED 비례 페널티
REWARD_WALL_PENALTY     = -0.5
REWARD_COVERAGE_NEW     = 10.0
REWARD_LIVING_COST      = -0.01
REWARD_LAP              = 500.0
REWARD_FINAL            = 5000.0
REWARD_DIST_TO_GOAL     = 0.05     # 경로 거리 shaping (대칭)

COVERAGE_CELL_SIZE      = 32

# 빠른 lap / 빠른 완주 보너스 — 인코스 학습 유도
REWARD_FAST_LAP_MAX        = 1000.0
FAST_LAP_TARGET_FRAMES     = 300
FAST_LAP_LIMIT_FRAMES      = 900
REWARD_FAST_FINISH_MAX     = 5000.0
FAST_FINISH_TARGET_FRAMES  = 1800
FAST_FINISH_LIMIT_FRAMES   = 4500
