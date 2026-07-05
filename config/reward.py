# config/reward.py
"""보상 가중치 — RewardCalculator 에서 참조.

균형 원칙 (lap/finish 신호가 forward/coverage 를 압도해야 함):
  - forward / coverage = "도로 위 떠돌기" 보상. 너무 크면 정책이 lap 무시.
  - checkpoint / lap / finish = "진행" 보상. 학습 신호의 주축.
이전 (1.0 / 10.0 / 500) 균형에서는 한 episode 의 누적 ep_rew 중 forward+coverage
가 ~12K, lap/finish 가 ~0K 였음 — 정책이 finish 학습 안 됨.
"""

REWARD_FORWARD_SPEED    = 0.4      # 1.0 → 0.4 (떠돌기 보상 축소)
REWARD_BACKWARD_PENALTY = 1.0      # speed<0 시 |speed|/MAX_SPEED 비례 페널티 (유지)
REWARD_WALL_PENALTY     = -0.5
REWARD_COVERAGE_NEW     = 3.0      # 10.0 → 3.0 (lap 보상 묻히지 않게)
REWARD_LIVING_COST      = -0.01
REWARD_LAP              = 1500.0   # 500 → 1500 (1 lap 가치 ↑↑)
REWARD_FINAL            = 5000.0
REWARD_CHECKPOINT       = 300.0    # 100 → 300 (한 lap 의 3 cp = +900 → forward 압도)
REWARD_DIST_TO_GOAL     = 0.05     # 경로 거리 shaping (대칭, 유지)

COVERAGE_CELL_SIZE      = 32

# 빠른 lap / 빠른 완주 보너스 — 인코스 학습 유도
REWARD_FAST_LAP_MAX        = 1000.0
FAST_LAP_TARGET_FRAMES     = 300
FAST_LAP_LIMIT_FRAMES      = 900
REWARD_FAST_FINISH_MAX     = 5000.0
FAST_FINISH_TARGET_FRAMES  = 1800
FAST_FINISH_LIMIT_FRAMES   = 4500
