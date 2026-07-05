# game/pathfinder.py
"""트랙 도로 그리드 BFS — 골까지 경로 거리 + walkable cells.

Track 의 픽셀 정보를 받아 32px 셀로 down-sample 후 8-방향 BFS.
- path_distance(x, y) : 도로 위 (x, y) 에서 골까지 픽셀 거리 (캐시된 grid 사용)
- walkable_cells     : random_spawn 용 도로 셀 중심 좌표 list

대형 트랙(5860x3240)+32px → 그리드 ~183x101, BFS <1ms.
"""
from collections import deque
import numpy as np
import pygame

from config.colors import COLOR_ROAD, COLOR_GOAL
from config.reward import COVERAGE_CELL_SIZE


_NEIGH = [
    (-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
    (-1, -1, 1.41421), (-1, 1, 1.41421), (1, -1, 1.41421), (1, 1, 1.41421),
]


class Pathfinder:
    def __init__(self, track, cell_size: int = None):
        self.track = track
        self.cell = cell_size or COVERAGE_CELL_SIZE
        self._dist_map = None
        self._walkable_cells = None

    # -------- lazy build --------
    def _ensure_built(self):
        if self._dist_map is not None:
            return
        if self.track.surface is None:
            self.track.load()
        cell = self.cell

        arr = pygame.surfarray.array3d(self.track.surface)
        walkable_px = (
            ((arr[:, :, 0] == COLOR_ROAD[0]) & (arr[:, :, 1] == COLOR_ROAD[1]) & (arr[:, :, 2] == COLOR_ROAD[2]))
            | ((arr[:, :, 0] == COLOR_GOAL[0]) & (arr[:, :, 1] == COLOR_GOAL[1]) & (arr[:, :, 2] == COLOR_GOAL[2]))
        ).T   # (H, W)

        H, W = walkable_px.shape
        gh, gw = H // cell, W // cell
        trimmed = walkable_px[:gh * cell, :gw * cell]
        cell_walkable = trimmed.reshape(gh, cell, gw, cell).any(axis=(1, 3))

        gx, gy = self.track.goal_center
        gcx, gcy = int(gx // cell), int(gy // cell)

        dist = np.full((gh, gw), np.inf, dtype=np.float64)
        if 0 <= gcy < gh and 0 <= gcx < gw and cell_walkable[gcy, gcx]:
            dist[gcy, gcx] = 0.0
            q = deque([(gcy, gcx)])
            while q:
                cy_, cx_ = q.popleft()
                d_here = dist[cy_, cx_]
                for dy, dx, cost in _NEIGH:
                    ny, nx = cy_ + dy, cx_ + dx
                    if 0 <= ny < gh and 0 <= nx < gw and cell_walkable[ny, nx]:
                        nd = d_here + cost
                        if nd < dist[ny, nx]:
                            dist[ny, nx] = nd
                            q.append((ny, nx))

        self._dist_map = dist
        reachable = int(np.isfinite(dist).sum())
        print(f"[pathfinder] BFS grid {gh}x{gw}, reachable {reachable}/{gh*gw}")

    # -------- public --------
    def path_distance(self, x: float, y: float) -> float:
        self._ensure_built()
        cx = int(x // self.cell)
        cy = int(y // self.cell)
        if 0 <= cx < self._dist_map.shape[1] and 0 <= cy < self._dist_map.shape[0]:
            d = self._dist_map[cy, cx]
            if np.isfinite(d):
                return float(d * self.cell)
        return float(self.track.width + self.track.height)

    @property
    def walkable_cells(self):
        if self._walkable_cells is None:
            self._ensure_built()
            ys, xs = np.where(np.isfinite(self._dist_map))
            half = self.cell // 2
            self._walkable_cells = [
                (int(x * self.cell + half), int(y * self.cell + half))
                for y, x in zip(ys, xs)
            ]
        return self._walkable_cells
