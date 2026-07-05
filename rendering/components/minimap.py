# rendering/components/minimap.py
"""우상단 미니맵.
- 사용자 차 중심 MINIMAP_VIEW_RANGE px 영역을 MINIMAP_SIZE 로 축소
- 사용자 점 (파랑) + opponents 점 (각자 색)
- 진행방향 표시 작은 선
"""
import math
import pygame

from config.ui import WIDTH, MINIMAP_SIZE, MINIMAP_VIEW_RANGE
from game.session import session


class Minimap:
    def draw(self, screen, car, track, opponents=None, checkpoints_hit: set = None):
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

        # 체크포인트 표시: hit 한 cp = 녹색, 미통과 cp = 회색
        cps = getattr(track, "checkpoints", None)
        if cps:
            hit = checkpoints_hit or set()
            for i, (cx, cy) in enumerate(cps):
                mx = int(center + (cx - car.x) * zoom)
                my = int(center + (cy - car.y) * zoom)
                if 0 <= mx < size and 0 <= my < size:
                    color = (80, 240, 100) if i in hit else (160, 160, 160)
                    pygame.draw.circle(surf, color, (mx, my), 4)
                    pygame.draw.circle(surf, (20, 20, 20), (mx, my), 4, 1)

        if opponents:
            for opp_car, opp_color in opponents:
                mx = int(center + (opp_car.x - car.x) * zoom)
                my = int(center + (opp_car.y - car.y) * zoom)
                if 0 <= mx < size and 0 <= my < size:
                    pygame.draw.circle(surf, opp_color, (mx, my), 4)

        # 미니맵 사용자 점: 차 색을 그대로 쓰면 어두운 차(검정) 가 안 보임 →
        # 너무 어두운 색은 흰색 fallback (luminance 한계 100/255)
        pc = session.car_color
        lum = 0.299 * pc[0] + 0.587 * pc[1] + 0.114 * pc[2]
        dot_color = pc if lum >= 100 else (240, 240, 240)
        pygame.draw.circle(surf, dot_color, (center, center), 5)
        rad = math.radians(car.angle)
        hx = int(center + math.cos(rad) * 9)
        hy = int(center - math.sin(rad) * 9)
        pygame.draw.line(surf, (255, 255, 255), (center, center), (hx, hy), 2)

        pygame.draw.rect(surf, (255, 255, 255), surf.get_rect(), 2)
        screen.blit(surf, (WIDTH - size - 10, 10))
