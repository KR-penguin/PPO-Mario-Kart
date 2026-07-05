# map_editor.py
"""맵 에디터 entry point — 메인 게임 안 거치고 바로 에디터 실행.

사용법:
    python map_editor.py

저장 위치: assets/tracks/<이름>.png + .json
조작:
  - 좌클릭 드래그: 현재 색으로 그리기
  - 우클릭 드래그: 잔디색으로 지움
  - 좌측 패널 클릭 또는 1~5 키: 도구 선택
  - 마우스 휠 / +,-: 브러시 크기 변경
  - Q / E: start_angle 5° 회전
  - S: 저장 (이름 입력)
  - L: 불러오기
  - C: 클리어
  - ESC: 종료
"""
import pygame

from config.ui import WIDTH, HEIGHT
from controls import HybridInput
from modes.map_editor import run_map_editor


if __name__ == "__main__":
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED | pygame.FULLSCREEN)
    pygame.display.set_caption("Map Editor")
    clock = pygame.time.Clock()
    device = HybridInput()
    try:
        run_map_editor(screen, clock, device)
    finally:
        pygame.quit()
