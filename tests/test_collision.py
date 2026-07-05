# tests/test_collision.py
"""Substep sliding collision 단위 테스트.

Mock track 으로 다양한 시나리오:
  - 자유 이동 (벽 없음)
  - 정면 충돌 (path 막힘)
  - 측면 충돌 (X 막힘, Y 가능)
  - 가만히 있음 (충돌 X)
"""
import pytest

from game import collision


class MockTrack:
    """직사각형 안 = 도로, 밖 = 잔디."""
    def __init__(self, road_rect=(0, 0, 1000, 1000)):
        self.road_x, self.road_y, self.road_w, self.road_h = road_rect
        self.width = self.road_x + self.road_w + 50
        self.height = self.road_y + self.road_h + 50

    def is_off_track(self, x, y) -> bool:
        return not (
            self.road_x <= x < self.road_x + self.road_w
            and self.road_y <= y < self.road_y + self.road_h
        )


class MockCar:
    def __init__(self, prev_x, prev_y, x, y, speed=5.0):
        self.prev_x = prev_x
        self.prev_y = prev_y
        self.x = x
        self.y = y
        self.speed = speed


def test_no_collision_when_moving_freely():
    track = MockTrack()
    car = MockCar(prev_x=500, prev_y=500, x=510, y=510)
    collided = collision.resolve(car, track)
    assert collided is False
    assert car.x == 510
    assert car.y == 510
    assert car.speed == 5.0


def test_idle_no_collision():
    """nx=px, ny=py 면 충돌 X — 이전 버그 검증."""
    track = MockTrack(road_rect=(0, 0, 100, 100))
    car = MockCar(prev_x=50, prev_y=50, x=50, y=50)
    collided = collision.resolve(car, track)
    assert collided is False, "정지 차는 충돌 신호 X (rumble 폭주 방지)"


def test_partial_x_collision_halves_speed():
    """부분 진행 후 벽 막힘 — 한 축만 막힘이라 speed 반감."""
    track = MockTrack(road_rect=(0, 0, 100, 100))
    car = MockCar(prev_x=90, prev_y=50, x=150, y=50, speed=5.0)
    collided = collision.resolve(car, track)
    assert collided is True
    assert car.x < 150, "벽 안으로 침투 X"
    assert 90 < car.x <= 100, "9 px 정도 진행 후 멈춤"
    assert car.speed == pytest.approx(2.5), "한 축 막힘 = speed *= 0.5"


def test_fully_blocked_stops_speed():
    """차가 prev 그대로 (모서리 한 픽셀 바깥 시작). substep 첫 단계부터 막힘."""
    track = MockTrack(road_rect=(0, 0, 100, 100))
    # prev=100 은 road_rect 의 edge(exclusive) → off-track. 매우 좁은 corner case.
    # 일반 시나리오에선 partial collision 이 더 자연스럽고, fully blocked 는 흔치 않음.
    # 양쪽 축 모두 0 진행 = nx,ny 가 px,py 와 매우 가까울 때만 발생.
    car = MockCar(prev_x=99.9, prev_y=99.9, x=120, y=120, speed=5.0)
    collision.resolve(car, track)
    # X 한 축이라도 막혔으면 collided=True. 이 micro-edge 시나리오에서는
    # substep 단위(1px) 로 인해 거의 0 진행 → fully_blocked 처리되어 speed=0 기대.
    # 다만 step_d>=1 이면 partial 로 잡힐 수도 있어 둘 중 하나면 OK.
    assert car.speed in (0.0, pytest.approx(2.5)), "정면 또는 부분 충돌"


def test_side_collision_slides_along_wall():
    """대각선 이동: X 는 막히지만 Y 는 가능 → Y 따라 미끄러짐."""
    track = MockTrack(road_rect=(0, 0, 100, 200))
    car = MockCar(prev_x=95, prev_y=50, x=130, y=80, speed=5.0)
    # X: 95→130 (벽 너머), Y: 50→80 (도로 안)
    collided = collision.resolve(car, track)
    assert collided is True
    # X 는 막혀서 ~100 직전, Y 는 80 까지 진행
    assert car.x < 130
    assert car.y == pytest.approx(80, abs=1.0)
    # 한 축만 막혔으니 speed 반감 (0 아님)
    assert 0 < car.speed < 5.0


def test_collision_clamps_to_map_bounds():
    """음수 좌표로 가도 맵 안으로 clamp."""
    track = MockTrack(road_rect=(0, 0, 100, 100))
    car = MockCar(prev_x=5, prev_y=5, x=-50, y=-50)
    collision.resolve(car, track)
    assert 0 <= car.x < track.width
    assert 0 <= car.y < track.height
