# controls/nav_mapping.py
"""메뉴 네비 입력 (up/down/left/right/confirm/cancel/pause) 의 raw 상태 읽기.

key/button 매핑이 한 곳에 모임 — 키 바꾸려면 여기만 수정.
"""
import pygame


NAV_KEYS = ("up", "down", "left", "right", "confirm", "cancel", "pause")


def read_keyboard() -> dict:
    keys = pygame.key.get_pressed()
    return {
        "up":      bool(keys[pygame.K_UP] or keys[pygame.K_w]),
        "down":    bool(keys[pygame.K_DOWN] or keys[pygame.K_s]),
        "left":    bool(keys[pygame.K_LEFT] or keys[pygame.K_a]),
        "right":   bool(keys[pygame.K_RIGHT] or keys[pygame.K_d]),
        "confirm": bool(keys[pygame.K_RETURN] or keys[pygame.K_SPACE]),
        "cancel":  bool(keys[pygame.K_ESCAPE]),
        "pause":   bool(keys[pygame.K_ESCAPE]),
    }


def read_gamepad(joy) -> dict:
    """joy 가 None 이거나 통신 에러면 빈 dict (모두 False)."""
    state = {k: False for k in NAV_KEYS}
    if joy is None:
        return state
    try:
        # D-pad
        if joy.get_numhats() > 0:
            hx, hy = joy.get_hat(0)
            if hy == 1:  state["up"] = True
            if hy == -1: state["down"] = True
            if hx == -1: state["left"] = True
            if hx == 1:  state["right"] = True
        # Left stick (큰 임계값 — 메뉴 부드럽게)
        lx = joy.get_axis(0)
        ly = joy.get_axis(1)
        if ly < -0.5: state["up"] = True
        if ly > 0.5:  state["down"] = True
        if lx < -0.5: state["left"] = True
        if lx > 0.5:  state["right"] = True
        # 버튼
        if joy.get_button(0): state["confirm"] = True
        if joy.get_button(1): state["cancel"] = True
        if joy.get_numbuttons() > 7 and joy.get_button(7):
            state["pause"] = True
    except pygame.error:
        pass
    return state
