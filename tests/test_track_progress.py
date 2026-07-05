# tests/test_track_progress.py
"""track_progress 의 segment 경계 동작.
- cps_hit 별로 progress 가 [seg_lo, seg_hi] 범위 안에 있는지
- lap 인정 시 lap_count 증가 + reset 동작
"""
import pytest


class _MockPathfinder:
    """path_distance 를 fixed map 으로 제공."""
    def __init__(self, mapping: dict, max_d: float = 100.0):
        self.mapping = mapping
        self._max = max_d

    def path_distance(self, x, y):
        return self.mapping.get((round(x, 2), round(y, 2)), 50.0)

    @property
    def max_path_distance(self):
        return self._max


class _MockTrack:
    def __init__(self):
        self.checkpoints = [(100.0, 0.0), (200.0, 0.0), (300.0, 0.0)]
        self.goal_center = (0.0, 0.0)


@pytest.fixture
def env_stub():
    """track_progress 만 호출할 수 있는 최소 stub."""
    from game.env import RacingEnv
    e = RacingEnv.__new__(RacingEnv)
    e.track = _MockTrack()
    e.lap_count = 0
    e._checkpoints_hit_in_order = []

    class _CarStub:
        x = 50.0
        y = 0.0
    e.car = _CarStub()
    # BFS distance map: 각 wp 의 distance + car 의 distance
    e.pathfinder = _MockPathfinder({
        (0.0, 0.0): 0.0,         # goal
        (100.0, 0.0): 25.0,      # cp0
        (200.0, 0.0): 50.0,      # cp1
        (300.0, 0.0): 75.0,      # cp2
        (50.0, 0.0): 12.5,       # car (= halfway 0 → cp0)
    }, max_d=100.0)
    return e


def test_track_progress_first_segment(env_stub):
    """cps_hit=0 → progress in [0, 1/4]. car halfway → ≈ 0.5/4 = 0.125."""
    p = env_stub.track_progress()
    assert 0.0 <= p <= 0.25
    assert p == pytest.approx(0.125, abs=0.01)


def test_track_progress_after_first_cp(env_stub):
    """cps_hit=1 → segment [1/4, 2/4]."""
    env_stub._checkpoints_hit_in_order = [0]
    env_stub.car.x = 150.0   # halfway cp0 → cp1
    env_stub.pathfinder.mapping[(150.0, 0.0)] = 37.5
    p = env_stub.track_progress()
    assert 0.25 <= p <= 0.50
    assert p == pytest.approx(0.375, abs=0.01)


def test_track_progress_lap_count_adds(env_stub):
    """lap_count 가 정수 부분으로 그대로 더해짐."""
    env_stub.lap_count = 2
    env_stub._checkpoints_hit_in_order = [0]
    env_stub.car.x = 150.0
    env_stub.pathfinder.mapping[(150.0, 0.0)] = 37.5
    p = env_stub.track_progress()
    assert 2.25 <= p <= 2.50
