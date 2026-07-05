# tests/test_track_colors.py
"""Track 의 색 분류 (is_off_track / is_goal / is_out_of_map)."""
import pygame
import pytest

from config.colors import COLOR_ROAD, COLOR_GOAL
from game.track import Track


@pytest.fixture
def synthetic_track(tmp_path):
    """간단한 mini 트랙 PNG 생성:
    - 흰 배경 (잔디)
    - 가운데 회색 사각형 (도로)
    - 도로 안 작은 녹색 사각형 (골)
    """
    pygame.init()
    surface = pygame.Surface((100, 100))
    surface.fill((255, 255, 255))   # 잔디
    pygame.draw.rect(surface, COLOR_ROAD, pygame.Rect(20, 20, 60, 60))
    pygame.draw.rect(surface, COLOR_GOAL, pygame.Rect(40, 40, 10, 10))
    path = tmp_path / "synth.png"
    pygame.image.save(surface, str(path))
    return str(path)


def test_road_detection(synthetic_track):
    t = Track(synthetic_track)
    t.load()
    assert t.is_off_track(50, 50) is False or t.is_goal(50, 50)
    # 명확히 road 영역 (골 사각형 밖)
    assert t.is_off_track(25, 25) is False, "도로 위에서 off_track=False"
    assert t.is_goal(25, 25) is False


def test_grass_detection(synthetic_track):
    t = Track(synthetic_track)
    t.load()
    assert t.is_off_track(5, 5) is True, "잔디 위에서 off_track=True"


def test_goal_detection(synthetic_track):
    t = Track(synthetic_track)
    t.load()
    assert t.is_goal(45, 45) is True
    assert t.is_off_track(45, 45) is False, "골은 walkable (off_track=False)"


def test_out_of_map(synthetic_track):
    t = Track(synthetic_track)
    t.load()
    assert t.is_out_of_map(-1, 50) is True
    assert t.is_out_of_map(50, -1) is True
    assert t.is_out_of_map(200, 200) is True
    assert t.is_out_of_map(50, 50) is False


def test_goal_center(synthetic_track):
    t = Track(synthetic_track)
    # 골 사각형 (40,40)~(50,50) 중심은 (44.5, 44.5)
    gx, gy = t.goal_center
    assert 40 <= gx <= 50
    assert 40 <= gy <= 50
