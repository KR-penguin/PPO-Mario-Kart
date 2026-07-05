# rendering/components/minimap.py
"""우상단 미니맵.
- 사용자 차 중심 MINIMAP_VIEW_RANGE px 영역을 MINIMAP_SIZE 로 축소
- 사용자 점 (파랑) + opponents 점 (각자 색)
- 진행방향 표시 작은 선
"""
import math
import pygame

from config.ui import WIDTH, MINIMAP_SIZE, MINIMAP_VIEW_RANGE
from rendering.sprite import PLAYER_COLOR


class Minimap:
    def draw(self, screen, car, track, opponents=None):
        size = MINIMAP_SIZE
        view_range = MINIMAP_VIEW_RANGE
        half = view_range // 2
        zoom = size / view_range

        surf = pygame.Surface((size, size))
        surf.fill((35, 35, 50))   # 어두운 푸른 회색 (트랙 회색과 구분)

        if track.surface is not None:
            src = pygame.Rect(int(car.x - half), int(car.y - half), view_range, view_range)
            clipped = src.clip(track.surface.get_rect())
            if clipped.width > 0 and clipped.height > 0:
                sub = track.surface.subsurface(clipped)
                dw = max(1, int(clipped.width * zoom))
                dh = max(1, int(clipped.height * zoom))
                scaled = pygame.transform.scale(sub, (dw, dh))
                surf.blit(scaled,
                          (int((clipped.x - src.x) * zoom),
                           int((clipped.y - src.y) * zoom)))

        center = size // 2

        if opponents:
            for opp_car, opp_color in opponents:
                mx = int(center + (opp_car.x - car.x) * zoom)
                my = int(center + (opp_car.y - car.y) * zoom)
                if 0 <= mx < size and 0 <= my < size:
                    pygame.draw.circle(surf, opp_color, (mx, my), 4)

        pygame.draw.circle(surf, PLAYER_COLOR, (center, center), 5)
        rad = math.radians(car.angle)
        hx = int(center + math.cos(rad) * 9)
        hy = int(center - math.sin(rad) * 9)
        pygame.draw.line(surf, (255, 255, 255), (center, center), (hx, hy), 2)

        pygame.draw.rect(surf, (255, 255, 255), surf.get_rect(), 2)
        screen.blit(surf, (WIDTH - size - 10, 10))
