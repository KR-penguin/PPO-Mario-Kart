# game/track.py
"""Track: 트랙 픽셀 정보. 도로/벽/골/체크포인트 판정.
BFS 거리맵 / walkable cells / path distance 는 game.pathfinder 로 분리.

Phase 8-D: MapData 우선 — JSON 의 checkpoint_order 가 있으면 그대로 사용.
없으면 기존 픽셀 스캔 자동 검출.
"""
import os
from collections import deque

import pygame
import numpy as np

from config.ui import WIDTH, HEIGHT
from config.colors import (
    COLOR_ROAD, COLOR_GOAL, COLOR_CHECKPOINT, COLOR_WARP, COLOR_TOLERANCE,
)


# 트랙 PNG 별 모듈-레벨 캐시 — 같은 트랙으로 여러 Track 인스턴스가 만들어져도
# 무거운 분석 (CP cluster, warp pad cluster, goal center) 을 1회만 수행.
# 경쟁 모드 3 env 로딩 + 첫 워프 진입 lag 제거 목적.
_CHECKPOINT_CACHE: dict = {}     # image_path → list[(x,y)]
_WARP_PAD_CACHE: dict = {}       # image_path → list[(x,y)]
_GOAL_CENTER_CACHE: dict = {}    # image_path → (cx, cy)


class Track:
    def __init__(self, image_path: str = "assets/tracks/track.png", map_data=None):
        """둘 중 하나 또는 둘 다.
        map_data: game.map_loader.MapData — checkpoint_order / start_angle 보유. 우선.
        image_path: legacy 또는 map_data 없을 때 PNG 경로.
        """
        if map_data is not None:
            self.image_path = map_data.image_path
            self.map_data = map_data
        else:
            self.image_path = image_path
            self.map_data = None
        self.surface = None
        self.width = WIDTH
        self.height = HEIGHT
        self._goal_center = None
        self._checkpoints: list | None = None   # [(cx, cy), ...] — CP + 워프 A 통합 시퀀스
        self._warp_pads: list | None = None     # [(ax,ay), (bx,by)] 또는 [] (0개)
        # checkpoints 시퀀스 안 워프 A 가 차지하는 index (없으면 None).
        # checkpoint_index_at 가 워프 A 영역에서도 이 index 반환 → 학습/lap 인정 통합.
        self._warp_a_idx: int | None = None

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
        """채널별 abs 차이 ≤ COLOR_TOLERANCE 면 같은 색.
        그림판/PNG 의 약간의 색 흔들림 안전 흡수.
        """
        return (
            abs(color[0] - target[0]) <= COLOR_TOLERANCE
            and abs(color[1] - target[1]) <= COLOR_TOLERANCE
            and abs(color[2] - target[2]) <= COLOR_TOLERANCE
        )

    def is_off_track(self, x, y) -> bool:
        color = self.get_color_at(x, y)
        if self._close(color, COLOR_ROAD): return False
        if self._close(color, COLOR_GOAL): return False
        if self._close(color, COLOR_CHECKPOINT): return False
        if self._close(color, COLOR_WARP): return False   # 워프 판도 walkable
        return True

    def is_goal(self, x, y) -> bool:
        return self._close(self.get_color_at(x, y), COLOR_GOAL)

    def is_checkpoint(self, x, y) -> bool:
        return self._close(self.get_color_at(x, y), COLOR_CHECKPOINT)

    def is_warp(self, x, y) -> bool:
        return self._close(self.get_color_at(x, y), COLOR_WARP)

    def is_out_of_map(self, x, y) -> bool:
        return x < 0 or x >= self.width or y < 0 or y >= self.height

    @property
    def checkpoints(self) -> list:
        """체크포인트 cluster + 워프 A 통합 waypoint 시퀀스 (BFS 정렬).

        워프가 있는 트랙은 워프 A 위치도 시퀀스에 포함 (CP 사이 어딘가).
        차가 워프 A 위로 가야 다음 CP 도달 가능한 단절 트랙 — 워프 진입 자체를
        waypoint 통과로 인정하면 obs 의 next_waypoint 가 그쪽을 가리켜 학습 안정.

        같은 트랙은 모듈 캐시 — 여러 RacingEnv 가 cluster scan 반복 X.
        """
        if self._checkpoints is not None:
            return self._checkpoints

        # MapData 의 명시 순서 우선 (JSON ground truth). 그 다음 워프 A 추가 (있으면).
        if self.map_data is not None and self.map_data.checkpoint_order:
            cps = list(self.map_data.checkpoint_order)
            self._checkpoints = self._add_warp_to_sequence(cps)
            return self._checkpoints

        # 모듈 캐시 hit
        if self.image_path in _CHECKPOINT_CACHE:
            self._checkpoints, self._warp_a_idx = _CHECKPOINT_CACHE[self.image_path]
            return self._checkpoints

        # 미스 — cluster 검출 + 워프 A 통합
        raw_cps = self._detect_checkpoints()
        self._checkpoints = self._add_warp_to_sequence(raw_cps)
        if self._checkpoints:
            _CHECKPOINT_CACHE[self.image_path] = (self._checkpoints, self._warp_a_idx)
            self._save_metadata_if_missing()
        return self._checkpoints

    def _add_warp_to_sequence(self, cps: list) -> list:
        """주행 순서: CP1 → WARP → CP2 → CP3.

        규약: 워프 A 는 항상 *첫 CP 직후* (index 1) 에 삽입. 사용자가 명시.
        BFS 자동 정렬에 의존하지 않고 고정 규약 — 워프 트랙은 무조건
        "출발 → 첫 CP → 워프 통과 → 나머지 CP 들" 순서.

        이미 cps 안에 워프 A 와 거의 같은 좌표가 있으면 (JSON 자동 저장 후 재실행)
        중복 추가 X — 그 위치의 index 만 _warp_a_idx 로 기억.

        워프 페어 없으면 cps 그대로.
        """
        pads = self.warp_pads
        if len(pads) != 2 or not cps:
            self._warp_a_idx = None
            return list(cps)
        warp_a = (float(pads[0][0]), float(pads[0][1]))

        # 중복 검사 — 이미 cps 안 워프 A 위치 ±5px 안에 entry 있으면 그 index 사용
        for i, (cx, cy) in enumerate(cps):
            if abs(cx - warp_a[0]) < 5.0 and abs(cy - warp_a[1]) < 5.0:
                self._warp_a_idx = i
                return list(cps)

        # 강제 삽입: 워프 A 는 첫 CP 직후 (index 1)
        result = list(cps)
        insert_at = 1 if len(result) >= 1 else 0
        result.insert(insert_at, warp_a)
        self._warp_a_idx = insert_at
        return result

    def _save_metadata_if_missing(self) -> None:
        """JSON 메타가 없으면 *_detect 결과* 로 새로 생성. 이미 있으면 noop.

        의도: 사용자가 트랙 PNG 만 만들어두면, 게임 처음 실행 시 자동으로
        JSON (start_angle + checkpoint_order) 이 생성되어 다음부터는 그 순서가
        ground truth. 사용자가 trick을 알고 싶거나 순서 바꾸려면 JSON 편집.

        race 안전: 같은 트랙으로 여러 worker 가 동시 호출해도 내용 동일 → atomic 보장 X 라도 OK.
        """
        if not self.image_path:
            return
        import json
        json_path = self.image_path.rsplit('.', 1)[0] + '.json'
        if os.path.isfile(json_path):
            return
        meta = {
            "name": os.path.splitext(os.path.basename(self.image_path))[0],
            "start_angle": float(self.map_data.start_angle) if self.map_data else 90.0,
            "difficulty": (self.map_data.difficulty if self.map_data else "medium"),
            "checkpoint_order": [
                {"x": float(x), "y": float(y)} for x, y in self._checkpoints
            ],
        }
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2, ensure_ascii=False)
            print(f"[track] JSON 자동 생성: {json_path}")
        except OSError as e:
            print(f"[track] JSON 저장 실패: {e}")

    def checkpoint_index_at(self, x, y) -> int | None:
        """차 위치가 waypoint 위면 시퀀스 ID 반환, 아니면 None.

        Waypoint = CP cluster 또는 워프 A 영역. 두 영역의 unified index 반환.
        - 워프 A 영역 (파랑, pad_idx==0) → self._warp_a_idx 반환
        - CP 영역 (진회색) → cps 중 가장 가까운 cluster index 반환
        """
        cps = self.checkpoints
        if not cps:
            return None
        # 워프 A 영역
        if self._warp_a_idx is not None and self.is_warp(x, y):
            if self.warp_pad_at(x, y) == 0:
                return self._warp_a_idx
        # CP 영역 — 가장 가까운 cluster center
        if not self.is_checkpoint(x, y):
            return None
        best_i, best_d2 = -1, float("inf")
        for i, (cx, cy) in enumerate(cps):
            # 워프 A index 는 skip (CP 픽셀 위인데 워프 A 와 가깝다는 fluke 차단)
            if i == self._warp_a_idx:
                continue
            d2 = (cx - x) ** 2 + (cy - y) ** 2
            if d2 < best_d2:
                best_d2, best_i = d2, i
        return best_i if best_i >= 0 else None

    def _detect_checkpoints(self) -> list:
        """체크포인트 cluster 중심 list 반환. 호출 순서:
        1) MapData.checkpoint_order 가 정의돼 있으면 그대로 사용 (8-D 의 ground truth)
        2) 아니면 COLOR_CHECKPOINT 픽셀 스캔 → connected components 자동 검출
        """
        if self.map_data is not None and self.map_data.checkpoint_order:
            cps = list(self.map_data.checkpoint_order)
            print(f"[track] MapData.checkpoint_order 사용: {len(cps)}개")
            for i, (cx, cy) in enumerate(cps):
                print(f"   #{i}: ({cx:.0f}, {cy:.0f})")
            return cps

        if self.surface is None:
            self.load()
        arr = pygame.surfarray.array3d(self.surface)
        mask = (
            (arr[:, :, 0] == COLOR_CHECKPOINT[0])
            & (arr[:, :, 1] == COLOR_CHECKPOINT[1])
            & (arr[:, :, 2] == COLOR_CHECKPOINT[2])
        ).T   # (H, W)

        ys, xs = np.where(mask)
        if len(xs) == 0:
            print("[track] WARNING: 체크포인트 픽셀 없음 — cp 시스템 비활성")
            return []

        visited = np.zeros_like(mask)
        components = []
        H, W = mask.shape
        for sy, sx in zip(ys, xs):
            if visited[sy, sx]:
                continue
            comp_xs, comp_ys = [], []
            q = deque([(sy, sx)])
            visited[sy, sx] = True
            while q:
                cy_, cx_ = q.popleft()
                comp_xs.append(cx_)
                comp_ys.append(cy_)
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ny, nx = cy_ + dy, cx_ + dx
                    if 0 <= ny < H and 0 <= nx < W and mask[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))
            if len(comp_xs) >= 50:
                components.append((
                    float(sum(comp_xs) / len(comp_xs)),
                    float(sum(comp_ys) / len(comp_ys)),
                ))

        # 픽셀 스캔 순서는 *주행 순서* 와 다를 수 있음 (워프/꼬불 트랙).
        # lap line center 부터 도로 BFS path distance 기준 정렬 — 주행 시 가까운 CP 부터.
        if components:
            components = self._sort_cps_by_path_distance(components)

        print(f"[track] 체크포인트 검출: {len(components)}개 (주행 순서 정렬)")
        for i, (cx, cy) in enumerate(components):
            print(f"   #{i}: ({cx:.0f}, {cy:.0f})")
        return components

    def _sort_cps_by_path_distance(self, components: list) -> list:
        """lap line center 에서 도로(walkable) 그리드 BFS → 각 CP cluster center 의
        path distance 측정 → 가까운 순으로 정렬. 워프 / CP / 골 픽셀도 walkable.

        효과: 차가 출발선부터 도로 따라 가다가 통과하는 CP 순으로 #0, #1, #2 부여.
        픽셀 스캔 순서 (top-left → bottom-right) 의 부조리 회피.
        """
        cell = 32   # COVERAGE_CELL_SIZE
        # int64 (253MB/채널) 대신 int16 (63MB/채널). 채널 한 번씩만 분리.
        arr = pygame.surfarray.array3d(self.surface)
        r = arr[:, :, 0].astype(np.int16)
        g = arr[:, :, 1].astype(np.int16)
        b = arr[:, :, 2].astype(np.int16)

        def _near(t):
            return (
                (np.abs(r - t[0]) <= COLOR_TOLERANCE)
                & (np.abs(g - t[1]) <= COLOR_TOLERANCE)
                & (np.abs(b - t[2]) <= COLOR_TOLERANCE)
            )
        walkable_px = (_near(COLOR_ROAD) | _near(COLOR_GOAL)
                       | _near(COLOR_CHECKPOINT) | _near(COLOR_WARP)).T
        H, W = walkable_px.shape
        gh, gw = H // cell, W // cell
        if gh == 0 or gw == 0:
            return components
        trimmed = walkable_px[:gh * cell, :gw * cell]
        cell_walkable = trimmed.reshape(gh, cell, gw, cell).any(axis=(1, 3))

        gx, gy = self.goal_center
        gcx, gcy = int(gx // cell), int(gy // cell)
        dist = np.full((gh, gw), np.inf, dtype=np.float64)
        if not (0 <= gcy < gh and 0 <= gcx < gw and cell_walkable[gcy, gcx]):
            return components   # fallback — 정렬 안 함

        # 8-방향 BFS (대각 1.41) — pathfinder 와 동일.
        neigh = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
                 (-1, -1, 1.41421), (-1, 1, 1.41421),
                 (1, -1, 1.41421), (1, 1, 1.41421)]
        dist[gcy, gcx] = 0.0
        q = deque([(gcy, gcx)])
        while q:
            cy_, cx_ = q.popleft()
            d_here = dist[cy_, cx_]
            for dy, dx, cost in neigh:
                ny, nx = cy_ + dy, cx_ + dx
                if 0 <= ny < gh and 0 <= nx < gw and cell_walkable[ny, nx]:
                    nd = d_here + cost
                    if nd < dist[ny, nx]:
                        dist[ny, nx] = nd
                        q.append((ny, nx))

        def _cp_dist(cp):
            cx_px, cy_px = cp
            cx = int(cx_px // cell)
            cy = int(cy_px // cell)
            if 0 <= cx < gw and 0 <= cy < gh:
                d = dist[cy, cx]
                if np.isfinite(d):
                    return d
            return float("inf")

        return sorted(components, key=_cp_dist)

    # -------- 워프 판 (파랑) — 0 또는 2개. A→B 단방향. --------
    @property
    def warp_pads(self) -> list:
        """워프 판 cluster 중심 좌표 list. 첫 호출 시 자동 검출 + 캐시.
        픽셀 스캔 순서 첫 cluster = A (인덱스 0), 두 번째 = B (인덱스 1).
        A 위 차는 B 로 텔레포트, B 는 단방향이라 trigger X.
        클러스터가 1개거나 3개 이상이면 [] 반환 (활성 X — 페어가 아니면 무시).
        같은 트랙은 모듈 캐시 — 첫 워프 진입 시 lag 제거.
        """
        if self._warp_pads is not None:
            return self._warp_pads
        if self.image_path in _WARP_PAD_CACHE:
            self._warp_pads = _WARP_PAD_CACHE[self.image_path]
            return self._warp_pads
        self._warp_pads = self._detect_warp_pads()
        _WARP_PAD_CACHE[self.image_path] = self._warp_pads
        return self._warp_pads

    def warp_pad_at(self, x, y) -> int | None:
        """차 위치가 워프 판 위면 인덱스(0=A, 1=B) 반환, 아니면 None."""
        if not self.is_warp(x, y):
            return None
        pads = self.warp_pads
        if len(pads) != 2:
            return None
        # 가장 가까운 pad center 기준
        best_i, best_d2 = -1, float("inf")
        for i, (px, py) in enumerate(pads):
            d2 = (px - x) ** 2 + (py - y) ** 2
            if d2 < best_d2:
                best_d2, best_i = d2, i
        return best_i

    def _detect_warp_pads(self) -> list:
        """COLOR_WARP 픽셀 cluster 검출. 정확히 2개여야 활성."""
        if self.surface is None:
            self.load()
        arr = pygame.surfarray.array3d(self.surface)
        # 워프는 정확 (0,0,255) 위주지만 ±TOLERANCE 안 변종도 잡기 위해 abs 비교
        mask = (
            (np.abs(arr[:, :, 0].astype(int) - COLOR_WARP[0]) <= COLOR_TOLERANCE)
            & (np.abs(arr[:, :, 1].astype(int) - COLOR_WARP[1]) <= COLOR_TOLERANCE)
            & (np.abs(arr[:, :, 2].astype(int) - COLOR_WARP[2]) <= COLOR_TOLERANCE)
        ).T

        ys, xs = np.where(mask)
        if len(xs) == 0:
            return []

        visited = np.zeros_like(mask)
        components = []
        H, W = mask.shape
        for sy, sx in zip(ys, xs):
            if visited[sy, sx]:
                continue
            comp_xs, comp_ys = [], []
            q = deque([(sy, sx)])
            visited[sy, sx] = True
            while q:
                cy_, cx_ = q.popleft()
                comp_xs.append(cx_)
                comp_ys.append(cy_)
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ny, nx = cy_ + dy, cx_ + dx
                    if 0 <= ny < H and 0 <= nx < W and mask[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))
            if len(comp_xs) >= 50:
                components.append((
                    float(sum(comp_xs) / len(comp_xs)),
                    float(sum(comp_ys) / len(comp_ys)),
                ))

        if not components:
            return []
        if len(components) != 2:
            print(f"[track] WARNING: 워프 판이 {len(components)}개 — 페어(2개) 만 허용, 비활성")
            return []
        print(f"[track] 워프 판: A={components[0]}  B={components[1]}")
        return components

    @property
    def goal_center(self):
        """골 픽셀들의 중심. 첫 호출 시 한 번 스캔 + 모듈 캐시."""
        if self._goal_center is not None:
            return self._goal_center
        if self.image_path in _GOAL_CENTER_CACHE:
            self._goal_center = _GOAL_CENTER_CACHE[self.image_path]
            return self._goal_center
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
        _GOAL_CENTER_CACHE[self.image_path] = self._goal_center
        return self._goal_center
