# tests/test_checkpoint_order.py
"""Phase 8-A: CP 순서 검증 (역주행 방지) 단위 테스트.

`RacingEnv` 의 `_checkpoints_hit_in_order` 가 0,1,...,N-1 순서대로 만 채워지고,
어긋난 CP 는 무시되는지 검증.

mock Track 으로 Env 의 cp 추적 로직만 단위 테스트 — pygame/PNG 없이.
"""
import math
import pytest

from config.game import N_CHECKPOINTS, START_ANGLE


class MockTrack:
    """checkpoint_index_at 만 통제하는 mock — 그 외엔 도로(off=False)."""
    def __init__(self, width=1000, height=1000):
        self.width = width
        self.height = height
        self.surface = None
        self._cp_at = None  # int | None — 다음 호출에 반환할 cp_idx
        self.checkpoints = [(100, 100), (200, 200), (300, 300)]
        # 골 라인은 (500, 500) 한 점만 "골"로 취급 — entering 판정 테스트용
        self._goal_pos = (500.0, 500.0)
        self._on_goal_override = False
        self.goal_center = (500.0, 500.0)

    def set_cp_at(self, idx):
        """다음 step 의 CP 위치 시뮬레이션."""
        self._cp_at = idx

    def set_on_goal(self, on: bool):
        self._on_goal_override = on

    def is_off_track(self, x, y):
        return False

    def is_goal(self, x, y):
        return self._on_goal_override

    def is_checkpoint(self, x, y):
        return self._cp_at is not None

    def checkpoint_index_at(self, x, y):
        return self._cp_at

    def is_out_of_map(self, x, y):
        return False

    def is_warp(self, x, y):
        return False

    def warp_pad_at(self, x, y):
        return None

    warp_pads = []

    def load(self):
        pass


@pytest.fixture
def env(monkeypatch):
    """RacingEnv 인스턴스 — Track 을 MockTrack 으로 교체."""
    from game.env import RacingEnv
    from game.car import Car

    # __init__ 안 Track 로드/pathfinder/렌더러 우회: 직접 인스턴스 조립
    e = RacingEnv.__new__(RacingEnv)
    e.car = Car()
    e.track = MockTrack()
    # Pathfinder 와 renderer 는 reset/step 의 본 시나리오에 안 쓰이므로 None placeholder
    e.pathfinder = None
    e.renderer = None

    # rewards
    from rewards import RewardCalculator
    e.reward_calc = RewardCalculator()

    # gym Box 스페이스 형식만 갖춰주면 됨 — 직접 조립
    import numpy as np
    from gymnasium import spaces
    from config.game import RAY_COUNT
    e.action_space = spaces.Box(low=-1.0, high=1.0, shape=(2,), dtype=np.float32)
    e.observation_space = spaces.Box(
        low=-1.0, high=1.0,
        shape=(4 + RAY_COUNT + 3 + 1 + 1,),
        dtype=np.float32,
    )
    e.random_spawn = False

    # 내부 상태 직접 초기화 (reset() 의 일부)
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

    # Phase 8-D: start_angle 은 이제 env 인스턴스 필드 (맵별로 다를 수 있음).
    # mock 은 config 기본값 사용.
    e.start_angle = START_ANGLE

    # Car 위치 — 정방향(START_ANGLE), 도로 위
    e.car.x = 100.0
    e.car.y = 100.0
    e.car.prev_x = 100.0
    e.car.prev_y = 100.0
    e.car.angle = START_ANGLE
    e.car.speed = 0.0
    e.enable_audio_cues = False

    return e


def _step(env, cp_idx=None, on_goal=False):
    """CP 픽셀 / 골 픽셀 상태를 mock 으로 설정하고 한 step.
    물리는 0 속도라 car 위치 안 변함 → 충돌 X, 순수 CP 추적만 검증.
    """
    env.track.set_cp_at(cp_idx)
    env.track.set_on_goal(on_goal)
    # action=0,0 → 차 정지
    return env.step([0.0, 0.0])


# -------- CP 순서 추적 --------
def test_checkpoint_in_order(env):
    """0 → 1 → 2 순서로 모두 추가."""
    _step(env, cp_idx=0)
    assert env._checkpoints_hit_in_order == [0]

    _step(env, cp_idx=None)   # cp 없는 곳 한 칸
    _step(env, cp_idx=1)
    assert env._checkpoints_hit_in_order == [0, 1]

    _step(env, cp_idx=None)
    _step(env, cp_idx=2)
    assert env._checkpoints_hit_in_order == [0, 1, 2]


def test_checkpoint_out_of_order_ignored(env):
    """0 다음에 2 진입 → 무시. 그 다음 1 진입 시 정상 추가."""
    _step(env, cp_idx=0)
    assert env._checkpoints_hit_in_order == [0]

    # 1 안 거치고 2 → 무시 (expected_next=1 인데 2 들어옴)
    _step(env, cp_idx=2)
    assert env._checkpoints_hit_in_order == [0], "순서 어긋난 CP 는 append X"

    # 다시 1 통과 → 정상 인정
    _step(env, cp_idx=1)
    assert env._checkpoints_hit_in_order == [0, 1]

    # 이제 2 → 정상
    _step(env, cp_idx=2)
    assert env._checkpoints_hit_in_order == [0, 1, 2]


def test_checkpoint_first_must_be_zero(env):
    """첫 CP 가 0 이 아니면 무시."""
    _step(env, cp_idx=2)
    assert env._checkpoints_hit_in_order == []

    _step(env, cp_idx=1)
    assert env._checkpoints_hit_in_order == []

    _step(env, cp_idx=0)
    assert env._checkpoints_hit_in_order == [0]


def test_repeat_same_checkpoint_no_double_count(env):
    """이미 통과한 CP 위 머물러도 한 번만."""
    _step(env, cp_idx=0)
    _step(env, cp_idx=0)
    _step(env, cp_idx=0)
    assert env._checkpoints_hit_in_order == [0]


def test_new_checkpoint_flag_only_on_in_order(env):
    """new_checkpoint_this_step 은 *순서 맞는* CP 에서만 True (reward 신호)."""
    _step(env, cp_idx=0)
    assert env._new_checkpoint_this_step is True

    _step(env, cp_idx=2)   # 어긋남
    assert env._new_checkpoint_this_step is False, "어긋난 CP 는 reward 신호 X"


# -------- Lap 인정 통합 --------
def test_lap_completed_requires_all_cps_in_order(env):
    """lap 라인 진입 시 N_CHECKPOINTS 다 in-order 통과 안 했으면 lap X."""
    # CP 0, 2 만 통과 (1 빠짐 → 어차피 어긋난 순서로 2 도 안 들어감)
    _step(env, cp_idx=0)
    _step(env, cp_idx=2)   # 무시됨

    # lap line 진입 시도
    obs, reward, terminated, truncated, info = _step(env, cp_idx=None, on_goal=True)
    assert env.lap_count == 0, "CP 미완 → lap 인정 X"


def test_lap_completed_when_all_cps_in_order(env):
    """0 → 1 → 2 순서 통과 후 lap line 진입 → lap+1."""
    # 모든 CP 순서대로
    _step(env, cp_idx=0)
    _step(env, cp_idx=1)
    _step(env, cp_idx=2)

    # 정방향(START_ANGLE) 유지 — fixture 가 이미 설정. 첫 step 전이 was_on_lap_line=False.
    _step(env, cp_idx=None, on_goal=True)
    assert env.lap_count == 1, "모든 CP in-order + 정방향 lap line 진입 → lap 인정"
    assert env._checkpoints_hit_in_order == [], "lap 인정 후 CP 카운터 리셋"


def test_reverse_direction_lap_rejected(env):
    """모든 CP 통과해도 역방향이면 lap 인정 X — 기존 forward_facing 가드."""
    _step(env, cp_idx=0)
    _step(env, cp_idx=1)
    _step(env, cp_idx=2)

    # 차 방향을 역방향으로 (START_ANGLE 의 정반대)
    env.car.angle = (START_ANGLE + 180) % 360

    _step(env, cp_idx=None, on_goal=True)
    assert env.lap_count == 0, "역방향 lap line 진입 → lap X"
