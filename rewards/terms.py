# rewards/terms.py
"""각 보상 항목을 작은 Strategy 클래스로 분리.

각 term 은:
  - .reset(): 에피소드 시작 시 내부 상태 클리어
  - .compute(ctx) -> float: 이번 step 의 누적 보상에 더할 값 반환

ctx 는 dict: 모든 term 이 같은 인터페이스로 받음.
  {
    "car": Car,                # speed, x, y, ...
    "collided": bool,
    "lap_completed": bool,
    "finished": bool,
    "lap_frames": int|None,
    "total_frames": int|None,
    "track": Track,            # path_distance(x, y) 등
  }

새 보상 항목 추가는 RewardTerm 구현체 1개 + RewardCalculator 의 list 에 등록 (OCP).
"""
import math
from typing import Optional, Set, Tuple

from config.reward import (
    REWARD_FORWARD_SPEED, REWARD_BACKWARD_PENALTY, REWARD_WALL_PENALTY,
    REWARD_COVERAGE_NEW, REWARD_LIVING_COST, REWARD_LAP, REWARD_FINAL,
    REWARD_CHECKPOINT, REWARD_DIST_TO_GOAL,
    COVERAGE_CELL_SIZE,
    REWARD_FAST_LAP_MAX, FAST_LAP_TARGET_FRAMES, FAST_LAP_LIMIT_FRAMES,
    REWARD_FAST_FINISH_MAX, FAST_FINISH_TARGET_FRAMES, FAST_FINISH_LIMIT_FRAMES,
)
from config.physics import MAX_SPEED


# -------- 헬퍼 --------
def _fast_bonus(frames: float, target: float, limit: float, max_bonus: float) -> float:
    """frames<=target → max_bonus, frames>=limit → 0, 사이는 linear."""
    if frames <= target:
        return max_bonus
    if frames >= limit:
        return 0.0
    return max_bonus * (limit - frames) / (limit - target)


# -------- 각 보상 항목 --------
class ForwardSpeedReward:
    """전진 속도 보상 + 후진 페널티 (역주행 차단)."""
    def reset(self): pass

    def compute(self, ctx) -> float:
        speed = ctx["car"].speed
        if speed >= 0:
            return (speed / MAX_SPEED) * REWARD_FORWARD_SPEED
        return -(abs(speed) / MAX_SPEED) * REWARD_BACKWARD_PENALTY


class WallPenalty:
    """벽 닿은 프레임당 페널티."""
    def reset(self): pass

    def compute(self, ctx) -> float:
        return REWARD_WALL_PENALTY if ctx["collided"] else 0.0


class LivingCost:
    """매 프레임 작은 음수 (빨리 끝내기 유도)."""
    def reset(self): pass

    def compute(self, ctx) -> float:
        return REWARD_LIVING_COST


class CoverageReward:
    """새 grid cell 방문 시 +REWARD_COVERAGE_NEW. 같은 셀 재방문 보상 X.
    제자리 빙빙 도는 정책 차단 + 트랙 진행 신호.
    """
    def __init__(self):
        self._visited: Set[Tuple[int, int]] = set()

    def reset(self):
        self._visited.clear()

    def compute(self, ctx) -> float:
        car = ctx["car"]
        cell = (int(car.x // COVERAGE_CELL_SIZE), int(car.y // COVERAGE_CELL_SIZE))
        if cell in self._visited:
            return 0.0
        self._visited.add(cell)
        return REWARD_COVERAGE_NEW

    @property
    def visited_cells(self) -> Set[Tuple[int, int]]:
        return self._visited


class PathDistanceShaping:
    """경로 거리(BFS) 가 줄어들면 보상, 늘어나면 페널티 (대칭).

    원형 트랙은 한 바퀴 동안 path_dist 가 증가→감소 반복하므로 비대칭 X.
    track.path_distance 가 없으면 (track=None) skip.
    lap 막 완료 시 path_dist 가 0 으로 점프하므로 그 step 의 delta 무시.
    """
    def __init__(self):
        self._prev: Optional[float] = None

    def reset(self):
        self._prev = None

    def compute(self, ctx) -> float:
        track = ctx.get("track")
        if track is None:
            return 0.0
        cur = track.path_distance(ctx["car"].x, ctx["car"].y)
        if self._prev is None:
            self._prev = cur
            return 0.0
        delta = self._prev - cur
        self._prev = cur
        if ctx["lap_completed"]:
            return 0.0   # lap reset 시 dist jump 무시
        return delta * REWARD_DIST_TO_GOAL


class CheckpointReward:
    """새 체크포인트 도달 시 +REWARD_CHECKPOINT. 학습 신호 강화 — 한 바퀴 정상 진행 유도."""
    def reset(self): pass

    def compute(self, ctx) -> float:
        return REWARD_CHECKPOINT if ctx.get("new_checkpoint") else 0.0


class LapBonus:
    """한 바퀴 통과 시 기본 보너스 + 빠른 lap 보너스."""
    def reset(self): pass

    def compute(self, ctx) -> float:
        if not ctx["lap_completed"]:
            return 0.0
        r = REWARD_LAP
        lap_frames = ctx.get("lap_frames")
        if lap_frames is not None:
            r += _fast_bonus(lap_frames, FAST_LAP_TARGET_FRAMES,
                             FAST_LAP_LIMIT_FRAMES, REWARD_FAST_LAP_MAX)
        return r


class FinishBonus:
    """LAPS_TO_WIN 바퀴 완주 보너스 + 빠른 완주 보너스."""
    def reset(self): pass

    def compute(self, ctx) -> float:
        if not ctx["finished"]:
            return 0.0
        r = REWARD_FINAL
        total = ctx.get("total_frames")
        if total is not None:
            r += _fast_bonus(total, FAST_FINISH_TARGET_FRAMES,
                             FAST_FINISH_LIMIT_FRAMES, REWARD_FAST_FINISH_MAX)
        return r
