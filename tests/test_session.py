# tests/test_session.py
"""Phase 8-C: Session (사용자 선택 상태) 단위 테스트."""
import pytest

from game.session import (
    session, Session, CAR_OPTIONS, DEFAULT_CAR_COLOR, get_player_color,
)


@pytest.fixture(autouse=True)
def _reset_session():
    """각 테스트 후 글로벌 session 초기화."""
    yield
    session.reset()


def test_default_car_color_is_mario_red():
    """default 캐릭터가 마리오 (빨강) — 이전엔 파랑이었으나 캐릭터 차로 변경됨."""
    session.reset()
    assert session.car_color == DEFAULT_CAR_COLOR
    assert session.car_color == (220, 30, 30)


def test_get_player_color_reflects_session():
    session.car_color = (255, 220, 30)
    assert get_player_color() == (255, 220, 30)


def test_session_reset_restores_default():
    session.car_color = (30, 30, 30)
    session.reset()
    assert session.car_color == DEFAULT_CAR_COLOR


def test_car_options_count_is_five():
    """마리오/루이지/요시/피치/쿠파 5 캐릭터."""
    assert len(CAR_OPTIONS) == 5


def test_car_options_have_color_and_name():
    for color, name in CAR_OPTIONS:
        assert isinstance(color, tuple) and len(color) == 3
        assert isinstance(name, str) and name


def test_dispatch_no_longer_includes_car_select():
    """UI flow 변경: car_select 는 메인 메뉴에서 빠짐 — 게임 진입 시 자동 호출."""
    from modes import DISPATCH
    assert "car_select" not in DISPATCH
    assert "map_select" not in DISPATCH


def test_dispatch_includes_nickname_settings():
    """메인 메뉴에서 닉네임 설정 UI 진입 가능."""
    from modes import DISPATCH
    assert "nickname" in DISPATCH


def test_nickname_default_is_none():
    session.reset()
    assert session.nickname is None


def test_nickname_reset_clears():
    session.nickname = "Alice"
    session.reset()
    assert session.nickname is None


def test_fresh_session_class_has_default():
    """새 Session() 인스턴스는 default 색으로 시작 (글로벌 의존 X)."""
    s = Session()
    assert s.car_color == DEFAULT_CAR_COLOR


# -------- difficulty (경쟁 모드 적응형 난이도) --------
def test_difficulty_starts_at_zero():
    session.reset()
    assert session.difficulty == 0


def test_bump_difficulty_increments_to_cap():
    from game.session import MAX_DIFFICULTY
    session.reset()
    session.bump_difficulty()
    assert session.difficulty == 1
    session.bump_difficulty()
    assert session.difficulty == 2
    # cap 도달 후 더 호출해도 그대로
    session.bump_difficulty()
    assert session.difficulty == MAX_DIFFICULTY == 2
    session.bump_difficulty()
    assert session.difficulty == 2


def test_reset_clears_difficulty():
    session.bump_difficulty()
    session.bump_difficulty()
    assert session.difficulty > 0
    session.reset()
    assert session.difficulty == 0


def test_difficulty_to_slot_mapping():
    """competition.py 의 DIFFICULTY_TO_SLOT 가 3개 슬롯에 매핑."""
    from modes.competition import DIFFICULTY_TO_SLOT
    from game.session import MAX_DIFFICULTY
    assert len(DIFFICULTY_TO_SLOT) == MAX_DIFFICULTY + 1
    assert DIFFICULTY_TO_SLOT == ["easy", "medium", "hard"]
