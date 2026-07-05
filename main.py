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
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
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
