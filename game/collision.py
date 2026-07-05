# game/collision.py
"""Substep sliding collision — Car 의 prev/new 위치 사이를 1px 단위로 axis-aligned 슬라이드.

분리 이유: Env.step() 가 너무 길어졌고, 충돌 처리 자체는 한 가지 책임(트랙 픽셀 query
↔ 차 좌표 보정). 단위 테스트도 Env mock 없이 가능해짐.

반환: (final_x, final_y, collided)
  collided=True 면 이번 step 에 한 축이라도 막힘. info 의 collision 신호로 사용.
"""


def _slide_axis(start: float, target: float, fixed: float, axis: str, track) -> float:
    """start→target 까지 axis 방향으로 1px 씩 전진, off-track 직전에 정지.
    axis='x' 면 fixed 는 y, axis='y' 면 fixed 는 x.
    """
    d = target - start
    if d == 0:
        return start
    steps = max(1, int(abs(d)) + 1)
    step_d = d / steps
    last_safe = start
    for i in range(1, steps + 1):
        test = start + step_d * i
        if axis == "x":
            if track.is_off_track(test, fixed):
                break
        else:
            if track.is_off_track(fixed, test):
                break
        last_safe = test
    return last_safe


def resolve(car, track) -> bool:
    """Car 의 prev_x/y → x/y 이동을 substep sliding 으로 처리.
    car 의 x, y, speed 를 in-place 수정. collided 반환.
    """
    nx, ny = car.x, car.y
    px, py = car.prev_x, car.prev_y

    # X축: start=px, target=nx, fixed_y=py
    final_x = _slide_axis(px, nx, py, "x", track)
    # Y축: start=py, target=ny, fixed_x=final_x
    final_y = _slide_axis(py, ny, final_x, "y", track)

    car.x = final_x
    car.y = final_y
    # 안전망: 맵 안으로 clamp
    car.x = max(0.0, min(track.width - 1.0, car.x))
    car.y = max(0.0, min(track.height - 1.0, car.y))

    # 충돌 판정:
    # - "이동 시도가 있었는가" 가 전제. 가만히 있으면(nx=px, ny=py) 충돌 X
    intended = (abs(nx - px) > 1e-6) or (abs(ny - py) > 1e-6)
    x_partial = abs(final_x - nx) > 1e-6
    y_partial = abs(final_y - ny) > 1e-6
    fully_blocked = intended and (
        abs(final_x - px) < 1e-6 and abs(final_y - py) < 1e-6
    )
    collided = intended and (fully_blocked or x_partial or y_partial)

    # 속도 처리
    if fully_blocked:
        car.speed = 0.0
    elif collided:
        car.speed *= 0.5

    return collided
