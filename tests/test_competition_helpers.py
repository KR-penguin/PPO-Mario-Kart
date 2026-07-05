# tests/test_competition_helpers.py
"""competition.py 의 순수 함수 + 1v1 PVE 구조 단위 테스트.

전체 race 루프는 pygame UI + PPO 모델 무거워서 통합 영역.
색 배정 / Racer dataclass / 카운트다운 / difficulty 매핑만 격리 검증.
"""
import pytest


# -------- 1+2 (3인전) 구조 --------
def test_difficulty_to_slot_three_levels():
    """경쟁의 AI 는 difficulty 0/1/2 에 따라 1개 slot 결정 — 그 slot 의 AI 가 NUM_AI_OPPONENTS 명."""
    from modes.competition import DIFFICULTY_TO_SLOT
    assert DIFFICULTY_TO_SLOT == ["easy", "medium", "hard"]


def test_num_ai_opponents_is_two():
    """경쟁 모드는 사용자 1 + AI 2 = 3 명."""
    from modes.competition import NUM_AI_OPPONENTS
    assert NUM_AI_OPPONENTS == 2


def test_no_ai_lineup_constant():
    """6인전 잔재 (AI_LINEUP / _assign_ai_colors) 가 남아 있지 않아야 함."""
    import modes.competition as comp
    assert not hasattr(comp, "AI_LINEUP")
    assert not hasattr(comp, "_assign_ai_colors")


def test_ai_colors_all_different_from_player():
    """플레이어가 어떤 색을 골라도 AI 색에 같은 게 안 들어옴."""
    from modes.competition import _ai_colors, NUM_AI_OPPONENTS
    from game.session import CAR_OPTIONS
    for pc, _ in CAR_OPTIONS:
        cols = _ai_colors(pc, NUM_AI_OPPONENTS)
        assert len(cols) == NUM_AI_OPPONENTS
        for c in cols:
            assert tuple(c) != tuple(pc)


def test_ai_colors_distinct_when_pool_sufficient():
    """플레이어 제외 후 4 색 → AI 2명은 distinct."""
    from modes.competition import _ai_colors
    from game.session import CAR_OPTIONS
    pc = CAR_OPTIONS[0][0]
    cols = _ai_colors(pc, 2)
    assert cols[0] != cols[1]


def test_ai_colors_fallback_when_player_color_not_in_options():
    """플레이어가 CAR_OPTIONS 에 없는 색이면 모든 옵션 색 사용 가능."""
    from modes.competition import _ai_colors
    weird = (100, 100, 100)
    cols = _ai_colors(weird, 3)
    assert len(cols) == 3
    for c in cols:
        assert isinstance(c, tuple) and len(c) == 3


def test_slot_display_name_with_index():
    """AI 이름에 인덱스 — 같은 slot 의 AI 들 구분."""
    from modes.competition import _slot_display_name
    assert _slot_display_name("easy") == "EASY"
    assert _slot_display_name("easy", 1) == "EASY 1"
    assert _slot_display_name("hard", 2) == "HARD 2"


# -------- Racer dataclass --------
def test_racer_dataclass_defaults():
    from modes.competition import Racer
    r = Racer(name="test", env=None, color=(0, 0, 0), is_player=False)
    assert r.finished_frame is None
    assert r.last_lap == 0
    assert r.slot == "player"
    assert r.deterministic is False


def test_racer_has_no_speed_factor_or_rubber_band():
    """이전 변경: speed_factor / rubber_band 제거됨."""
    from modes.competition import Racer
    r = Racer(name="t", env=None, color=(0, 0, 0), is_player=False)
    for attr in ("speed_factor", "rubber_band", "max_catch_up", "max_slow_down"):
        assert not hasattr(r, attr), f"{attr} 가 아직 남아있음"


def test_no_reverse_override_helper():
    """reverse override 가 학습 정책을 방해해서 완전 제거됨."""
    import modes.competition as comp
    assert not hasattr(comp, "_maybe_override_for_reverse")
    for const in ("REVERSE_ALIGN_THRESH", "REVERSE_DETECT_FRAMES", "REVERSE_CORRECT_FRAMES"):
        assert not hasattr(comp, const), f"{const} 가 아직 남아있음"


def test_racer_has_no_reverse_fields():
    """Racer 에서 reverse_streak / correct_frames_left 제거됨."""
    from modes.competition import Racer
    r = Racer(name="t", env=None, color=(0, 0, 0), is_player=False)
    for attr in ("reverse_streak", "correct_frames_left"):
        assert not hasattr(r, attr), f"{attr} 가 아직 남아있음"


# -------- 카운트다운 --------
def test_countdown_slow_total_for_competition():
    """경쟁은 COUNTDOWN_SLOW (3.5초) 사용."""
    from modes.game_loop import COUNTDOWN_SLOW
    total = sum(d for _, d in COUNTDOWN_SLOW)
    assert total == 210   # 60+60+60+30 = 3.5s @ 60fps


def test_countdown_state_lifecycle():
    """CountdownState 가 frame 누적 후 자동 종료."""
    from modes.game_loop import CountdownState
    cd = CountdownState([("3", 2), ("Go!", 1)])
    assert cd.active
    assert cd.text == "3"
    cd.tick()                # frame=1
    assert cd.text == "3"
    cd.tick()                # frame=2 → idx 1 로 넘김
    assert cd.text == "Go!"
    cd.tick()                # frame=1, duration=1 → idx 2 → 끝
    assert not cd.active
    assert cd.text is None


# -------- 결과 판정 --------
def test_compute_player_rank_when_player_finishes_first():
    """플레이어 finished_frame < AI finished_frame → 1위."""
    from modes.competition import Racer, _compute_player_rank

    class _Env:
        def track_progress(self):
            return 0

    p = Racer(name="P", env=_Env(), color=(0, 0, 1), is_player=True,
              finished_frame=1000)
    a = Racer(name="A", env=_Env(), color=(1, 0, 0), is_player=False,
              finished_frame=2000)
    assert _compute_player_rank([p, a], p) == 1


def test_compute_player_rank_when_ai_finishes_first():
    from modes.competition import Racer, _compute_player_rank

    class _Env:
        def track_progress(self):
            return 0

    p = Racer(name="P", env=_Env(), color=(0, 0, 1), is_player=True)
    a = Racer(name="A", env=_Env(), color=(1, 0, 0), is_player=False,
              finished_frame=1500)
    assert _compute_player_rank([p, a], p) == 2
