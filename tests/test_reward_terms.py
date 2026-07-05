# tests/test_reward_terms.py
"""RewardTerm 단위 테스트 — Track / Env 없이 mock car 로 직접 검증."""
import pytest

from config.physics import MAX_SPEED
from config.reward import (
    REWARD_FORWARD_SPEED, REWARD_BACKWARD_PENALTY, REWARD_WALL_PENALTY,
    REWARD_COVERAGE_NEW, REWARD_LIVING_COST, REWARD_LAP, REWARD_FINAL,
    REWARD_FAST_LAP_MAX, FAST_LAP_TARGET_FRAMES, FAST_LAP_LIMIT_FRAMES,
)
from rewards.terms import (
    ForwardSpeedReward, WallPenalty, LivingCost,
    CoverageReward, LapBonus, FinishBonus, _fast_bonus,
)


class MockCar:
    def __init__(self, x=0, y=0, speed=0):
        self.x, self.y, self.speed = x, y, speed


def _ctx(car, **kw):
    base = {
        "car": car,
        "collided": False,
        "lap_completed": False,
        "finished": False,
        "lap_frames": None,
        "total_frames": None,
        "track": None,
    }
    base.update(kw)
    return base


# -------- ForwardSpeedReward --------
def test_forward_full_speed():
    car = MockCar(speed=MAX_SPEED)
    assert ForwardSpeedReward().compute(_ctx(car)) == pytest.approx(REWARD_FORWARD_SPEED)


def test_forward_zero():
    assert ForwardSpeedReward().compute(_ctx(MockCar(speed=0.0))) == 0.0


def test_backward_penalty():
    car = MockCar(speed=-MAX_SPEED)
    r = ForwardSpeedReward().compute(_ctx(car))
    assert r == pytest.approx(-REWARD_BACKWARD_PENALTY)


# -------- WallPenalty --------
def test_wall_penalty_when_collided():
    assert WallPenalty().compute(_ctx(MockCar(), collided=True)) == REWARD_WALL_PENALTY


def test_wall_penalty_zero_otherwise():
    assert WallPenalty().compute(_ctx(MockCar(), collided=False)) == 0.0


# -------- LivingCost --------
def test_living_cost_constant():
    assert LivingCost().compute(_ctx(MockCar())) == REWARD_LIVING_COST


# -------- CoverageReward --------
def test_coverage_new_cell():
    cov = CoverageReward()
    car = MockCar(x=100, y=100)
    assert cov.compute(_ctx(car)) == REWARD_COVERAGE_NEW


def test_coverage_repeated_cell_no_reward():
    cov = CoverageReward()
    car = MockCar(x=100, y=100)
    cov.compute(_ctx(car))   # first visit
    assert cov.compute(_ctx(car)) == 0.0   # same cell, no reward


def test_coverage_reset_clears_visited():
    cov = CoverageReward()
    car = MockCar(x=100, y=100)
    cov.compute(_ctx(car))
    cov.reset()
    assert cov.compute(_ctx(car)) == REWARD_COVERAGE_NEW   # again new


# -------- LapBonus --------
def test_lap_bonus_basic():
    """lap 완료 — frames 정보 없으면 기본 보너스만."""
    r = LapBonus().compute(_ctx(MockCar(), lap_completed=True))
    assert r == REWARD_LAP


def test_lap_bonus_fast():
    """매우 빠른 lap (TARGET 이하) → max bonus 추가."""
    r = LapBonus().compute(_ctx(MockCar(), lap_completed=True,
                                lap_frames=FAST_LAP_TARGET_FRAMES - 50))
    assert r == REWARD_LAP + REWARD_FAST_LAP_MAX


def test_lap_bonus_too_slow():
    """LIMIT 이상이면 bonus 0."""
    r = LapBonus().compute(_ctx(MockCar(), lap_completed=True,
                                lap_frames=FAST_LAP_LIMIT_FRAMES + 100))
    assert r == REWARD_LAP


def test_lap_bonus_not_completed():
    assert LapBonus().compute(_ctx(MockCar(), lap_completed=False)) == 0.0


# -------- FinishBonus --------
def test_finish_bonus_basic():
    r = FinishBonus().compute(_ctx(MockCar(), finished=True))
    assert r == REWARD_FINAL


def test_finish_bonus_not_finished():
    assert FinishBonus().compute(_ctx(MockCar(), finished=False)) == 0.0


# -------- _fast_bonus 곡선 --------
def test_fast_bonus_linear_interpolation():
    target, limit, max_b = 100, 500, 1000.0
    assert _fast_bonus(50, target, limit, max_b) == max_b      # 이하 → full
    assert _fast_bonus(target, target, limit, max_b) == max_b
    assert _fast_bonus(limit, target, limit, max_b) == 0.0     # 이상 → 0
    assert _fast_bonus(600, target, limit, max_b) == 0.0
    # 중간: 300 → (500-300)/(500-100) * 1000 = 500
    assert _fast_bonus(300, target, limit, max_b) == pytest.approx(500.0)
