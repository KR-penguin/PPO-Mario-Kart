# tests/test_celebration.py
"""Phase 8-B: Celebration 트로피 로딩 + 안전 동작 검증.

headless pygame (SDL_VIDEODRIVER=dummy, conftest 설정) + display surface 필요.
트로피 PNG 파일이 있으면 정상 로드, 없으면 sentinel (1x1) 로 fallback 후 그리기 스킵.
"""
import os
import pytest
import pygame


@pytest.fixture(autouse=True)
def _pygame_display():
    """convert_alpha + font 렌더 모두 가능하도록 display + font 초기화."""
    pygame.display.init()
    pygame.font.init()
    surf = pygame.display.set_mode((320, 240))
    yield surf
    pygame.font.quit()
    pygame.display.quit()


def test_trophy_loads_if_file_exists():
    """assets/ui/trophy.png 가 있으면 _load_trophy 가 실제 surface 반환."""
    from rendering.celebration import Celebration, TROPHY_DISPLAY_SIZE, TROPHY_PATH
    if not os.path.isfile(TROPHY_PATH):
        pytest.skip("trophy.png missing — skipping load test")

    c = Celebration()
    trophy = c._load_trophy()
    assert trophy is not None
    assert trophy.get_width() == TROPHY_DISPLAY_SIZE
    assert trophy.get_height() == TROPHY_DISPLAY_SIZE


def test_trophy_fallback_when_missing(monkeypatch):
    """파일 없을 때 sentinel(1x1) 로 fallback — _draw_victory 가 트로피 그리기 스킵."""
    from rendering import celebration as cel_mod
    monkeypatch.setattr(cel_mod, "TROPHY_PATH", "nonexistent/path/trophy.png")

    c = cel_mod.Celebration()
    trophy = c._load_trophy()
    assert trophy is not None
    assert trophy.get_width() == 1, "sentinel 표시"


def test_trophy_cached(monkeypatch):
    """_load_trophy 호출 시 매번 새 surface 안 만들고 캐시 반환."""
    from rendering.celebration import Celebration, TROPHY_PATH
    if not os.path.isfile(TROPHY_PATH):
        pytest.skip("trophy.png missing")

    c = Celebration()
    first = c._load_trophy()
    second = c._load_trophy()
    assert first is second, "두 번째 호출은 같은 surface (캐시)"


def test_celebration_victory_runs_without_error(_pygame_display):
    """start(victory) → 여러 frame update_and_draw — 예외 X."""
    from rendering.celebration import Celebration
    c = Celebration()
    c.start("승리!", color=(80, 240, 130), style="victory")
    for _ in range(5):
        c.update_and_draw(_pygame_display)
    assert c.frames_left >= 0   # 정상 카운트다운


def test_celebration_defeat_runs_without_error(_pygame_display):
    """defeat 경로 — 트로피 그리기 안 함."""
    from rendering.celebration import Celebration
    c = Celebration()
    c.start("패배", color=(220, 220, 220), style="defeat")
    for _ in range(5):
        c.update_and_draw(_pygame_display)
