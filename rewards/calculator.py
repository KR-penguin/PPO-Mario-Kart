# rewards/calculator.py
"""RewardCalculator: 여러 RewardTerm 을 묶어 매 step 합산.

- reset() 시 모든 term 의 내부 상태 클리어.
- compute(...) 가 ctx 만들어 각 term 에 전달.
- visited_cells 속성은 CoverageReward 의 set 을 노출 (Renderer 가 미니맵용으로 사용).
"""
from typing import Set, Tuple

from rewards.terms import (
    ForwardSpeedReward, WallPenalty, LivingCost,
    CoverageReward, PathDistanceShaping,
    CheckpointReward, LapBonus, FinishBonus,
)


class RewardCalculator:
    def __init__(self):
        self._forward = ForwardSpeedReward()
        self._wall = WallPenalty()
        self._living = LivingCost()
        self._coverage = CoverageReward()
        self._path = PathDistanceShaping()
        self._checkpoint = CheckpointReward()
        self._lap_bonus = LapBonus()
        self._finish_bonus = FinishBonus()

        # 누적 순서가 명확하도록 list 로도 보유. 새 term 추가는 여기에 append.
        self._terms = [
            self._forward,
            self._wall,
            self._living,
            self._coverage,
            self._path,
            self._checkpoint,
            self._lap_bonus,
            self._finish_bonus,
        ]

    def reset(self) -> None:
        for t in self._terms:
            t.reset()

    def compute(self, car, *, collided: bool,
                lap_completed: bool = False, finished: bool = False,
                lap_frames: int = None, total_frames: int = None,
                track=None, new_checkpoint: bool = False) -> float:
        ctx = {
            "car": car,
            "collided": collided,
            "lap_completed": lap_completed,
            "finished": finished,
            "lap_frames": lap_frames,
            "total_frames": total_frames,
            "track": track,
            "new_checkpoint": new_checkpoint,
        }
        return sum(t.compute(ctx) for t in self._terms)

    @property
    def visited_cells(self) -> Set[Tuple[int, int]]:
        return self._coverage.visited_cells
