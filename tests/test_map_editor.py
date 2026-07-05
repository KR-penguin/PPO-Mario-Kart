# tests/test_map_editor.py
"""Phase 8-E: 맵 에디터 핵심 로직 단위 테스트.

UI 자체 (pygame 이벤트 루프) 는 통합 테스트 영역 — 내부 헬퍼만 검증.
"""
import os
import pytest
import pygame


@pytest.fixture(autouse=True)
def _pygame_display():
    pygame.display.init()
    pygame.font.init()
    surf = pygame.display.set_mode((100, 100))
    yield surf
    pygame.font.quit()
    pygame.display.quit()


@pytest.fixture
def tmp_tracks(tmp_path, monkeypatch):
    d = tmp_path / "tracks"
    d.mkdir()
    monkeypatch.setattr("game.map_loader.TRACKS_DIR", str(d))
    monkeypatch.setattr("modes.map_editor.TRACKS_DIR", str(d))
    return d


# ----------- _next_default_name -----------
def test_next_default_name_first(tmp_tracks):
    from modes.map_editor import _next_default_name
    assert _next_default_name() == "map_001"


def test_next_default_name_skips_existing(tmp_tracks):
    """map_001.png 있으면 다음 = map_002."""
    from modes.map_editor import _next_default_name
    # 빈 PNG 만들기
    surf = pygame.Surface((16, 16))
    pygame.image.save(surf, str(tmp_tracks / "map_001.png"))
    assert _next_default_name() == "map_002"


def test_next_default_name_gaps_skipped(tmp_tracks):
    """map_001 + map_003 있으면 map_002 발견 (현재는 1-from-empty)."""
    from modes.map_editor import _next_default_name
    surf = pygame.Surface((16, 16))
    pygame.image.save(surf, str(tmp_tracks / "map_001.png"))
    pygame.image.save(surf, str(tmp_tracks / "map_003.png"))
    # 알고리즘은 1부터 +1 — 002 가 비어 있으니 반환
    assert _next_default_name() == "map_002"


# ----------- _detect_cp_order -----------
def test_detect_cp_order_empty():
    from modes.map_editor import _detect_cp_order
    canvas = pygame.Surface((64, 64))
    canvas.fill((130, 200, 130))   # 잔디
    assert _detect_cp_order(canvas) == []


def test_detect_cp_order_single_cluster():
    """CP 색 정사각형 한 덩어리 → 1개 cluster 반환."""
    from modes.map_editor import _detect_cp_order
    from config.colors import COLOR_CHECKPOINT
    canvas = pygame.Surface((64, 64))
    canvas.fill((130, 200, 130))
    # 8x8 = 64 픽셀 클러스터 (>= 30 threshold)
    for x in range(10, 18):
        for y in range(10, 18):
            canvas.set_at((x, y), COLOR_CHECKPOINT)
    cps = _detect_cp_order(canvas)
    assert len(cps) == 1
    cx, cy = cps[0]
    assert 13 <= cx <= 14   # 클러스터 중심
    assert 13 <= cy <= 14


def test_detect_cp_order_multiple_clusters():
    """떨어진 두 클러스터 → 2개 cluster, 픽셀 스캔 순서 (top-left 먼저)."""
    from modes.map_editor import _detect_cp_order
    from config.colors import COLOR_CHECKPOINT
    canvas = pygame.Surface((128, 64))
    canvas.fill((130, 200, 130))
    # cluster A: x=10..17, y=10..17
    for x in range(10, 18):
        for y in range(10, 18):
            canvas.set_at((x, y), COLOR_CHECKPOINT)
    # cluster B: x=80..87, y=40..47
    for x in range(80, 88):
        for y in range(40, 48):
            canvas.set_at((x, y), COLOR_CHECKPOINT)
    cps = _detect_cp_order(canvas)
    assert len(cps) == 2
    # 첫 cluster 가 더 위/왼쪽 (스캔 순서)
    assert cps[0][1] < cps[1][1]


def test_detect_cp_order_ignores_tiny_noise():
    """30 픽셀 미만은 노이즈로 무시."""
    from modes.map_editor import _detect_cp_order
    from config.colors import COLOR_CHECKPOINT
    canvas = pygame.Surface((64, 64))
    canvas.fill((130, 200, 130))
    # 4x4 = 16 픽셀 (threshold 30 미만) → 무시
    for x in range(10, 14):
        for y in range(10, 14):
            canvas.set_at((x, y), COLOR_CHECKPOINT)
    assert _detect_cp_order(canvas) == []


# ----------- dispatch 등록 -----------
def test_map_editor_NOT_in_main_dispatch():
    """맵 에디터는 메인 메뉴에서 분리됨 — 별도 entry (root map_editor.py).
    DISPATCH 에 등록되지 않은 게 정상.
    """
    from modes import DISPATCH
    assert "map_editor" not in DISPATCH


def test_train_NOT_in_main_dispatch():
    """학습도 별도 entry (root train.py). DISPATCH 에 등록되지 않음."""
    from modes import DISPATCH
    assert "train" not in DISPATCH


def test_map_editor_module_still_importable():
    """별도 entry 가 import 할 수 있어야 함."""
    from modes.map_editor import run_map_editor   # noqa: F401


# ----------- TOOLS 상수 -----------
def test_tools_have_required_colors():
    """5개 도구 — road/grass/cp/goal/eraser. 각 색이 트랙 색 규약과 일치."""
    from modes.map_editor import TOOLS
    from config.colors import COLOR_ROAD, COLOR_GOAL, COLOR_CHECKPOINT
    keys = [k for k, _, _ in TOOLS]
    assert keys == ["road", "grass", "cp", "goal", "eraser"]
    by_key = {k: c for k, _, c in TOOLS}
    assert by_key["road"] == COLOR_ROAD
    assert by_key["goal"] == COLOR_GOAL
    assert by_key["cp"] == COLOR_CHECKPOINT
