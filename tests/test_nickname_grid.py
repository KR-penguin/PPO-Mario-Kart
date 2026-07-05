# tests/test_nickname_grid.py
"""닉네임 입력 OSK 그리드 — 빈 셀 nav 건너뛰기 검증.

ALL_CELLS=78, GRID 14×6=84 → 마지막 row 우측 6칸이 빈 셀.
nav 가 빈 셀에 머무르면 confirm 해도 무동작 ("선택 안 된 것처럼" 보임) → 회귀 방지.
"""
import pytest

from ui.nickname_input import (
    ALL_CELLS, GRID_COLS, GRID_ROWS,
    _is_empty_cell, _skip_empty,
)


def test_grid_has_empty_trailing_cells():
    """84 cells - 78 entries = 6 빈 셀 (마지막 row 우측)."""
    assert GRID_ROWS * GRID_COLS - len(ALL_CELLS) == 6


def test_is_empty_cell_basic():
    assert _is_empty_cell(0, 0) is False
    last_row = GRID_ROWS - 1
    # 마지막 row 의 col 0 ~ (len % COLS - 1) 까지는 valid
    last_idx = len(ALL_CELLS) - 1
    last_row_calc, last_col_calc = divmod(last_idx, GRID_COLS)
    assert _is_empty_cell(last_row_calc, last_col_calc) is False
    # 그 다음 칸부터 빈 셀
    assert _is_empty_cell(last_row_calc, last_col_calc + 1) is True
    # 마지막 row 마지막 col 도 빈 셀
    assert _is_empty_cell(last_row, GRID_COLS - 1) is True


def test_skip_empty_right_from_last_valid_wraps_to_col0():
    """마지막 valid 셀에서 오른쪽 → 빈 셀 건너 → col 0 (같은 row 또는 다음 row)."""
    last_row, last_col = divmod(len(ALL_CELLS) - 1, GRID_COLS)
    # 오른쪽 이동 시작 위치를 빈 셀로 잡고 skip 호출
    r, c = _skip_empty(last_row, last_col + 1, 0, 1)
    # wrap → col 0 로 이동했다가 valid 만나면 멈춤. col=0 의 같은 row 는 valid (idx=last_row*14)
    assert not _is_empty_cell(r, c)


def test_skip_empty_down_from_empty_to_valid():
    """row 4 의 col 8 (valid) → row 5 col 8 (빈 셀) → wrap row 0 col 8 (valid)."""
    # row 5 col 8 이 빈 셀이라고 가정
    if not _is_empty_cell(GRID_ROWS - 1, 8):
        pytest.skip("이 그리드 구성에선 row 5 col 8 가 valid")
    r, c = _skip_empty(GRID_ROWS - 1, 8, 1, 0)
    assert not _is_empty_cell(r, c)
    assert c == 8   # column 유지


def test_skip_empty_already_valid_returns_same():
    """이미 valid 셀이면 그대로 반환 (이동 X)."""
    r, c = _skip_empty(0, 0, 0, 1)
    assert (r, c) == (0, 0)


def test_skip_empty_never_returns_empty():
    """모든 시작점/방향에서 _skip_empty 결과는 항상 valid 셀."""
    for r in range(GRID_ROWS):
        for c in range(GRID_COLS):
            for drow, dcol in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                nr, nc = _skip_empty(r, c, drow, dcol)
                assert not _is_empty_cell(nr, nc), \
                    f"start=({r},{c}) dir=({drow},{dcol}) → ({nr},{nc}) 빈 셀"
