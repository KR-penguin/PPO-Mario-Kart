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

from config.colors import COLOR_ROAD, COLOR_GOAL, COLOR_CHECKPOINT, COLOR_WARP, COLOR_TOLERANCE
from config.reward import COVERAGE_CELL_SIZE


_NEIGH = [
    (-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
    (-1, -1, 1.41421), (-1, 1, 1.41421), (1, -1, 1.41421), (1, 1, 1.41421),
]


# 트랙별 BFS 결과 모듈-레벨 캐시 — 같은 트랙으로 여러 RacingEnv (player + AI×N) 만들 때
# 첫 env 만 BFS, 나머지는 dict hit (수십 ms). competition 3 env 로딩 시간 단축.
_DIST_CACHE: dict = {}        # (image_path, cell) → np.ndarray (dist map)
_WALKABLE_CELLS_CACHE: dict = {}  # (image_path, cell) → list[(x,y)]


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
        # 트랙별 cache — 같은 트랙 PNG 면 BFS 결과 재사용 (3 env 로딩 빠르게).
        cache_key = (getattr(self.track, "image_path", None), self.cell)
        if cache_key in _DIST_CACHE:
            self._dist_map = _DIST_CACHE[cache_key]
            return

        if self.track.surface is None:
            self.track.load()
        cell = self.cell

        # int16 사용 — int64 (253MB/채널 @ 4320×7680) 대신 63MB. 채널 한 번씩만.
        arr = pygame.surfarray.array3d(self.track.surface)
        r = arr[:, :, 0].astype(np.int16)
        g = arr[:, :, 1].astype(np.int16)
        b = arr[:, :, 2].astype(np.int16)

        def _near(target):
            return (
                (np.abs(r - target[0]) <= COLOR_TOLERANCE)
                & (np.abs(g - target[1]) <= COLOR_TOLERANCE)
                & (np.abs(b - target[2]) <= COLOR_TOLERANCE)
            )

        walkable_px = (
            _near(COLOR_ROAD) | _near(COLOR_GOAL)
            | _near(COLOR_CHECKPOINT) | _near(COLOR_WARP)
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
        _DIST_CACHE[cache_key] = dist
        reachable = int(np.isfinite(dist).sum())
        print(f"[pathfinder] BFS grid {gh}x{gw}, reachable {reachable}/{gh*gw} (cached)")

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
    def max_path_distance(self) -> float:
        """도달 가능한 셀들 중 가장 먼 거리 (픽셀 단위).
        track_progress 의 정규화 분모로 사용 — 한 lap 의 도로 path 길이의 ≈ 절반
        (loop 트랙 가정). 0 이면 BFS 실패.
        """
        self._ensure_built()
        finite = self._dist_map[np.isfinite(self._dist_map)]
        if finite.size == 0:
            return 0.0
        return float(finite.max() * self.cell)

    @property
    def walkable_cells(self):
        if self._walkable_cells is not None:
            return self._walkable_cells
        cache_key = (getattr(self.track, "image_path", None), self.cell)
        if cache_key in _WALKABLE_CELLS_CACHE:
            self._walkable_cells = _WALKABLE_CELLS_CACHE[cache_key]
            return self._walkable_cells
        self._ensure_built()
        ys, xs = np.where(np.isfinite(self._dist_map))
        half = self.cell // 2
        cells = [
            (int(x * self.cell + half), int(y * self.cell + half))
            for y, x in zip(ys, xs)
        ]
        self._walkable_cells = cells
        _WALKABLE_CELLS_CACHE[cache_key] = cells
        return cells
