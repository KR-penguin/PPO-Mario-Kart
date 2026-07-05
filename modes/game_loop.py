# modes/game_loop.py
"""공통 game loop boilerplate.

각 모드 함수가 매 frame 시작에 호출:
  chrome = handle_frame_chrome(device, screen, clock)
  if chrome != "continue": return chrome

반환값:
  - "quit": 창 닫힘 또는 pause→quit → 모드 즉시 종료, main 도 종료
  - "menu": pause→quit to menu → 모드 종료, main 은 메뉴로 복귀
  - "continue": 정상 진행
"""
import pygame

from ui.menu import run_pause_menu


def handle_frame_chrome(device, screen, clock) -> str:
    """이벤트 펌프 + nav 갱신 + pause 메뉴 검사. 반환은 모드가 어떻게 끝낼지 시그널."""
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return "quit"

    device.update_nav_state()

    if device.is_pause_pressed():
        result = run_pause_menu(screen, clock, device)
        if result == "quit":
            return "quit"
        if result == "quit_to_menu":
            return "menu"
        # "resume" 은 그냥 continue 로
    return "continue"


class RumbleCooldown:
    """벽 충돌 진동 cooldown — 매 frame state 추적."""
    def __init__(self, frames: int = 30):
        self.max_cooldown = frames
        self.remaining = 0

    def trigger_if_collided(self, info: dict, device):
        if info.get("collided") and self.remaining == 0:
            device.rumble()
            self.remaining = self.max_cooldown
        self.remaining = max(0, self.remaining - 1)
