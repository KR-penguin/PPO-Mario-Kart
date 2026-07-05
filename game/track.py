# game/track.py
"""Track: 트랙 픽셀 정보. 도로/벽/골 판정만 책임 (SRP).
BFS 거리맵 / walkable cells / path distance 는 game.pathfinder 로 분리.
"""
import pygame
import numpy as np

from config.ui import WIDTH, HEIGHT
from config.colors import COLOR_ROAD, COLOR_GOAL, COLOR_TOLERANCE


class Track:
    def __init__(self, image_path: str = "assets/tracks/track.png"):
        self.image_path = image_path
        self.surface = None
        self.width = WIDTH
        self.height = HEIGHT
        self._goal_center = None

    def load(self):
        if self.surface is not None:
            return
        if not pygame.get_init():
            pygame.init()
        img = pygame.image.load(self.image_path)
        # display 없으면 convert 스킵 (학습 headless).
        try:
            img = img.convert()
        except pygame.error:
            pass
        self.surface = img
        self.width = self.surface.get_width()
        self.height = self.surface.get_height()

    def get_color_at(self, x, y):
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.surface.get_at((int(x), int(y)))[:3]
        return (255, 255, 255)   # 맵 밖은 잔디로 취급

    def _close(self, color, target) -> bool:
        return (abs(color[0] - target[0]) <= COLOR_TOLERANCE
                and abs(color[1] - target[1]) <= COLOR_TOLERANCE
                and abs(color[2] - target[2]) <= COLOR_TOLERANCE)

    def is_off_track(self, x, y) -> bool:
        color = self.get_color_at(x, y)
        if self._close(color, COLOR_ROAD): return False
        if self._close(color, COLOR_GOAL): return False
        return True

    def is_goal(self, x, y) -> bool:
        return self._close(self.get_color_at(x, y), COLOR_GOAL)

    def is_out_of_map(self, x, y) -> bool:
        return x < 0 or x >= self.width or y < 0 or y >= self.height

    @property
    def goal_center(self):
        """골 픽셀들의 중심. 첫 호출 시 한 번 스캔."""
        if self._goal_center is None:
            if self.surface is None:
                self.load()
            arr = pygame.surfarray.array3d(self.surface)
            mask = (
                (arr[:, :, 0] == COLOR_GOAL[0])
                & (arr[:, :, 1] == COLOR_GOAL[1])
                & (arr[:, :, 2] == COLOR_GOAL[2])
            )
            xs, ys = np.where(mask)
            if len(xs) > 0:
                self._goal_center = (float(xs.mean()), float(ys.mean()))
            else:
                print("[track] WARNING: 골 픽셀 없음 → 트랙 중앙 fallback")
                self._goal_center = (self.width / 2.0, self.height / 2.0)
        return self._goal_center
