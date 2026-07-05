# tests/test_warp.py
"""파란색 워프 판 (A→B 단방향) + collision immunity 검증."""
import pytest


class MockTrack:
    """워프 동작만 통제. 다른 표면 검사는 모두 walkable / no-special."""
    def __init__(self, pads=()):
        self.width = 1000
        self.height = 1000
        self.surface = None
        self._pads = list(pads)
        self.goal_center = (500.0, 500.0)
        self.checkpoints = []
        self._on_warp = None   # None | 0 (A) | 1 (B) — 다음 검사에 반환할 idx

    @property
    def warp_pads(self):
        return self._pads

    def warp_pad_at(self, x, y):
        return self._on_warp

    def set_on_warp(self, idx):
        self._on_warp = idx

    def is_off_track(self, x, y): return False
    def is_goal(self, x, y): return False
    def is_checkpoint(self, x, y): return False
    def is_warp(self, x, y): return self._on_warp is not None
    def checkpoint_index_at(self, x, y): return None
    def is_out_of_map(self, x, y): return False
    def load(self): pass


@pytest.fixture
def env():
    """워프 동작에 필요한 최소 RacingEnv stub."""
    from game.env import RacingEnv
    from game.car import Car
    from rewards import RewardCalculator
    from config.game import START_ANGLE, RAY_COUNT
    import numpy as np
    from gymnasium import spaces

    e = RacingEnv.__new__(RacingEnv)
    e.car = Car()
    e.track = MockTrack(pads=[(100.0, 100.0), (800.0, 800.0)])
    e.pathfinder = None
    e.renderer = None
    e.reward_calc = RewardCalculator()
    e.action_space = spaces.Box(low=-1.0, high=1.0, shape=(2,), dtype=np.float32)
    e.observation_space = spaces.Box(
        low=-1.0, high=1.0, shape=(4 + RAY_COUNT + 3 + 1 + 1,), dtype=np.float32,
    )
    e.random_spawn = False
    e.frames = 0
    e._total_reward = 0.0
    e.lap_count = 0
    e._was_on_lap_line = False
    e._lap_popup_frames = 0
    e._lap_start_frame = 0
    e._checkpoints_hit_in_order = []
    e._new_checkpoint_this_step = False
    e.lap_times = []
    e._last_lap_frames = 0
    e.start_angle = START_ANGLE

    e.car.x = 50.0
    e.car.y = 50.0
    e.car.prev_x = 50.0
    e.car.prev_y = 50.0
    e.car.angle = START_ANGLE
    e.car.speed = 0.0
    e.enable_audio_cues = False   # 테스트 — SFX 재생 X
    return e


def test_stepping_on_A_starts_warp_interpolation(env):
    """A 진입 step 에서 warp 시작만 — 보간은 다음 step 부터.
    warp_to_x/y 가 B 로, immunity=120 으로 설정.
    """
    env.track.set_on_warp(0)
    env.step([0.0, 0.0])
    bx, by = env.track.warp_pads[1]
    assert env.car.warp_to_x == pytest.approx(bx)
    assert env.car.warp_to_y == pytest.approx(by)
    assert env.car.warp_total_frames == 120


def test_stepping_on_A_sets_immunity(env):
    env.track.set_on_warp(0)
    env.step([0.0, 0.0])
    # 시작 step: _start_warp 후 immunity=120 (이 step 에서는 보간 진행 X)
    assert env.car.warp_immunity == 120


def test_warp_completes_after_total_frames(env):
    """시작 step(1) + 보간 step(120) = 총 121 step 후 차가 B 에 정확히 도착."""
    env.track.set_on_warp(0)
    env.step([0.0, 0.0])   # 시작 — 위치 변화 X
    env.track.set_on_warp(None)
    for _ in range(120):
        env.step([0.0, 0.0])
    bx, by = env.track.warp_pads[1]
    assert env.car.x == pytest.approx(bx, abs=1.0)
    assert env.car.y == pytest.approx(by, abs=1.0)
    assert env.car.warp_immunity == 0


def test_stepping_on_B_does_NOT_teleport(env):
    """B 는 단방향 — trigger X."""
    env.car.x = 800.0
    env.car.y = 800.0
    env.car.prev_x = 800.0
    env.car.prev_y = 800.0
    env.track.set_on_warp(1)   # B 위
    env.step([0.0, 0.0])
    # 위치 변화 X
    assert env.car.x == pytest.approx(800.0)
    assert env.car.y == pytest.approx(800.0)
    assert env.car.warp_immunity == 0


def test_immunity_decrements_each_step(env):
    # 보간 중에는 from/to 필요 — 단순화 위해 from/to 같은 위치 (정지된 보간)
    env.car.warp_immunity = 5
    env.car.warp_total_frames = 5
    env.car.warp_from_x = env.car.x
    env.car.warp_from_y = env.car.y
    env.car.warp_to_x = env.car.x
    env.car.warp_to_y = env.car.y
    env.track.set_on_warp(None)
    env.step([0.0, 0.0])
    assert env.car.warp_immunity == 4
    env.step([0.0, 0.0])
    assert env.car.warp_immunity == 3


def test_immunity_blocks_immediate_rewarp(env):
    """보간 진행 중에는 새 A 진입해도 추가 워프 trigger X."""
    env.track.set_on_warp(0)   # A
    env.step([0.0, 0.0])
    target_before = (env.car.warp_to_x, env.car.warp_to_y)
    # 진행 중 또 A 진입 mock — warp_to 변경 X
    env.track.set_on_warp(0)
    env.step([0.0, 0.0])
    assert env.car.warp_immunity > 0
    assert (env.car.warp_to_x, env.car.warp_to_y) == target_before


def test_no_warp_when_pad_idx_none(env):
    """워프 판 아닌 곳에서는 noop."""
    env.track.set_on_warp(None)
    env.step([0.0, 0.0])
    assert env.car.x == pytest.approx(50.0)
    assert env.car.warp_immunity == 0


def test_cooldown_set_after_warp_finish_blocks_immediate_rewarp(env):
    """워프 끝난 직후 cooldown 동안 다시 A 위에 있어도 trigger X.
    (cluster center 가 가까우면 도착 위치가 A 로 잡히는 무한 루프 차단)
    """
    # 워프 시작
    env.track.set_on_warp(0)
    env.step([0.0, 0.0])   # _start_warp (immunity=120 set)
    env.track.set_on_warp(None)
    # 120 frame 보간 후 immunity=0 + cooldown=60
    for _ in range(120):
        env.step([0.0, 0.0])
    assert env.car.warp_immunity == 0
    assert env.car.warp_cooldown == 60

    # cooldown 동안 차가 다시 A 위라고 mock 해도 워프 X
    env.track.set_on_warp(0)
    env.step([0.0, 0.0])
    assert env.car.warp_immunity == 0, "cooldown 동안 새 워프 trigger 차단"
    assert env.car.warp_cooldown == 59

    # cooldown 동안 워프 X 영역으로 이동시켜 cooldown 만 소진
    env.track.set_on_warp(None)
    for _ in range(59):
        env.step([0.0, 0.0])
    assert env.car.warp_cooldown == 0

    # 이제 A 위 진입 → 정상 trigger
    env.track.set_on_warp(0)
    env.step([0.0, 0.0])
    assert env.car.warp_immunity == 120
