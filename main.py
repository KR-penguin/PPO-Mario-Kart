# main.py
"""진입점. pygame 초기화 + 메뉴 루프 + 모드 dispatch.
모드 구현은 modes/ 하위. 게임 로직은 game/, 렌더링은 rendering/, 보상은 rewards/.
"""
import pygame

from config.ui import WIDTH, HEIGHT
from controls import HybridInput
from ui.menu import run_main_menu
from modes import DISPATCH


def main():
    pygame.init()
    # 전체 화면: SCALED 로 게임 내부 해상도 1280x720 유지 + 모니터 해상도에 맞춰 자동 스케일.
    # 모든 UI 좌표 계산이 1280x720 기준이라 코드 변경 없이 큰 화면 대응.
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED | pygame.FULLSCREEN)
    pygame.display.set_caption("Racing RL")
    clock = pygame.time.Clock()
    device = HybridInput()

    while True:
        choice = run_main_menu(screen, clock, device)
        if choice == "quit":
            break
        fn = DISPATCH.get(choice)
        if fn is None:
            continue
        if fn(screen, clock, device) == "quit":
            break

    pygame.quit()


if __name__ == "__main__":
    main()
