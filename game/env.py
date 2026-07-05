# game/env.py
"""RacingEnv (gym.Env). step() 가 collision/observation/reward 모듈에 위임.
- 충돌: game.collision.resolve(car, track) → collided
- obs: game.observation.build(car, track)
- reward: rewards.RewardCalculator.compute(...)
- lap counter: env 안에 hysteresis 로 직접 관리 (Track 도, Calculator 도 lap 모름)
"""
import math
import random
import gymnasium as gym
from gymnasium import spaces
import numpy as np

from config.physics import MAX_FRAMES
from config.game import RAY_COUNT, LAPS_TO_WIN, N_CHECKPOINTS, START_ANGLE
from config.reward import COVERAGE_CELL_SIZE

from game.car import Car
from game.track import Track
from game.pathfinder import Pathfinder
from game import collision, observation
from rewards import RewardCalculator


def _alignment(car_angle_deg: float, start_angle: float) -> float:
    """차 진행방향과 정방향(start_angle) 의 dot product.
    +1=정방향, 0=수직, -1=역방향. start_angle 은 맵마다 다를 수 있음 (8-D).
    """
    fwd_rad = math.radians(start_angle)
    fwd = (math.cos(fwd_rad), -math.sin(fwd_rad))
    car_rad = math.radians(car_angle_deg)
    return math.cos(car_rad) * fwd[0] + (-math.sin(car_rad)) * fwd[1]


class RacingEnv(gym.Env):
    """단일 차 racing 환경. opponents 는 외부에서 별도 RacingEnv 인스턴스로.

    Phase 8-D: map_name 또는 track_path 로 트랙 지정 가능.
    - map_name: assets/tracks/<name>.png + (선택) .json 자동 로드 (MapData)
    - track_path: 레거시 — 단일 PNG 경로
    - 둘 다 미지정: session.current_map 사용 (없으면 default "track")
    """

    def __init__(self, random_spawn: bool = False,
                 track_path: str | None = None,
                 map_name: str | None = None,
                 enable_audio_cues: bool = True):
        super().__init__()
        self.random_spawn = random_spawn
        # 학습용 SubprocVecEnv worker 들이 워프 진입 시 SFX 재생하면 mixer 폭탄.
        # train.py 가 env_kwargs={"enable_audio_cues": False} 로 모든 worker 끔.
        self.enable_audio_cues = enable_audio_cues

        self.action_space = spaces.Box(low=-1.0, high=1.0, shape=(2,), dtype=np.float32)
        # obs = 4 basic + RAY_COUNT raycast + 3 goal + 1 forward_alignment + 1 cp_progress
        self.observation_space = spaces.Box(
            low=-1.0, high=1.0,
            shape=(4 + RAY_COUNT + 3 + 1 + 1,),
            dtype=np.float32,
        )

        # 트랙 결정 우선순위:
        # 1) map_name 명시
        # 2) track_path 명시 (레거시)
        # 3) session.current_map (기본 흐름)
        if map_name is None and track_path is None:
            try:
                from game.session import session
                map_name = session.current_map
            except Exception:
                pass

        if map_name is not None:
            from game.map_loader import load_map, list_maps
            self.track = None
            self.start_angle = START_ANGLE
            # 1) 명시된 map → 2) 다른 가용 트랙 → 3) default Track() 순으로 시도
            candidates = [map_name] + [m for m in list_maps() if m != map_name]
            for cand in candidates:
                try:
                    map_data = load_map(cand)
                    self.track = Track(map_data=map_data)
                    self.start_angle = map_data.start_angle
                    if cand != map_name:
                        print(f"[env] '{map_name}' 없음 → fallback '{cand}'")
                    break
                except FileNotFoundError as e:
                    print(f"[env] {e}")
                    continue
            if self.track is None:
                # 최후의 fallback — default 경로 (없으면 load() 시 다시 fail)
                self.track = Track()
                self.start_angle = START_ANGLE
        else:
            self.track = Track(image_path=track_path or "assets/tracks/track.png")
            self.start_angle = START_ANGLE

        self.car = Car()
        self.track.load()
        self.pathfinder = Pathfinder(self.track)
        self.reward_calc = RewardCalculator()

        # GameRenderer lazy import (순환 회피).
        from rendering import GameRenderer
        self.renderer = GameRenderer()

        self.frames = 0
        self._total_reward = 0.0
        self.lap_count = 0
        self._was_on_lap_line = False
        self._lap_popup_frames = 0
        self._lap_start_frame = 0
        # 통과한 CP 를 도달 순서대로 보관. 0,1,...,N-1 의 *정확한 순서* 로 채워야
        # lap 인정 — 역주행/순서 무시 차단. 어긋난 CP 는 무시(append 안 함, 보상 X).
        self._checkpoints_hit_in_order: list = []
        self._new_checkpoint_this_step: bool = False   # reward 신호용
        self.lap_times: list = []   # 각 lap 의 소요 frame 수 — solo 모드 ranking 용
        self._last_lap_frames: int = 0   # popup 표시용 (직전 lap 시간)

    # -------- gym API --------
    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.car.reset()

        # 기본 spawn: lap line 중심 + map 정방향(self.start_angle). Track 의 초록 픽셀 중심.
        gx, gy = self.track.goal_center
        self.car.x = float(gx)
        self.car.y = float(gy)
        self.car.angle = self.start_angle
        self.car.prev_x = self.car.x
        self.car.prev_y = self.car.y

        # Random spawn (학습용). lap line 근처 + 정방향 jitter 만 — 의도된 시나리오:
        # "출발선에서 정방향 출발 → CP 0 → 1 → 2 → 출발선" 한 episode = 한 lap.
        # 이전 (도로 전체 random + 360° random) 은 CP 순서 검증과 충돌해서
        # 매 episode CP 2 부터 시작하는 듯한 무시 패턴이 학습 신호를 죽임.
        if self.random_spawn:
            gx, gy = self.track.goal_center
            for _ in range(30):
                sx = float(gx + random.uniform(-60.0, 60.0))
                sy = float(gy + random.uniform(-60.0, 60.0))
                if not self.track.is_off_track(sx, sy):
                    self.car.x = sx
                    self.car.y = sy
                    self.car.angle = (self.start_angle + random.uniform(-20.0, 20.0)) % 360
                    self.car.prev_x = sx
                    self.car.prev_y = sy
                    break

        self.frames = 0
        self._total_reward = 0.0
        self.lap_count = 0
        self._lap_popup_frames = 0
        self._lap_start_frame = 0
        self._checkpoints_hit_in_order.clear()
        self._new_checkpoint_this_step = False
        self.lap_times.clear()
        self._last_lap_frames = 0
        self._was_on_lap_line = self.track.is_goal(self.car.x, self.car.y)
        self.reward_calc.reset()
        # 사전 캐시 — 첫 step / 첫 워프 진입 시 lag 제거.
        # 모듈 캐시가 적용되어 있어서 두 번째 env 부터는 빠른 dict hit.
        _ = self.track.checkpoints
        _ = self.track.warp_pads
        return self._build_obs(), {}

    # -------- 워프 보간 (2초 동안 A→B 이동, collision 무시) --------
    def _start_warp(self, target_xy):
        """A 위 진입 시 호출. 차의 angle 을 B 방향으로 돌리고 보간 시작."""
        import math
        ax, ay = self.car.x, self.car.y
        bx, by = float(target_xy[0]), float(target_xy[1])
        self.car.warp_from_x = ax
        self.car.warp_from_y = ay
        self.car.warp_to_x = bx
        self.car.warp_to_y = by
        self.car.warp_total_frames = 120   # 2초 @ 60fps
        self.car.warp_immunity = 120
        # 차 angle 을 B 향으로 (pygame y-down)
        self.car.angle = math.degrees(math.atan2(-(by - ay), bx - ax)) % 360
        # SFX 는 game-mode env (enable_audio_cues=True) 에서만 — 학습 worker 는 skip.
        if self.enable_audio_cues:
            from audio import sfx
            sfx.play("AccelRing")
        print(f"[warp] A({ax:.0f},{ay:.0f}) -> B({bx:.0f},{by:.0f}) over 120f")

    def _step_warp_interp(self):
        """보간 한 step. warp_immunity 가 줄어들수록 B 에 가까워짐."""
        total = max(1, self.car.warp_total_frames)
        # immunity 가 시작 시 total → 끝 시 0. progress = 1 - immunity/total → 0..1 (도착)
        # 단 마지막 frame 에 즉시 도착하도록 (total - immunity + 1) / total 사용.
        self.car.warp_immunity -= 1
        elapsed = total - self.car.warp_immunity   # 1..total
        t = elapsed / total
        self.car.x = self.car.warp_from_x + (self.car.warp_to_x - self.car.warp_from_x) * t
        self.car.y = self.car.warp_from_y + (self.car.warp_to_y - self.car.warp_from_y) * t
        # 맵 밖 안전 clamp
        self.car.x = max(0.0, min(self.track.width - 1.0, self.car.x))
        self.car.y = max(0.0, min(self.track.height - 1.0, self.car.y))
        # prev 도 업데이트 — immunity 끝나서 collision 켜질 때 sliding base 가 현재 위치
        self.car.prev_x = self.car.x
        self.car.prev_y = self.car.y

    def _build_obs(self):
        """observation.build 에 cp progress + 맵 정방향 + 다음 waypoint 전달.

        다음 waypoint = 아직 통과 안 한 첫 waypoint (CP 또는 워프 A). 모두 통과
        후엔 goal_center. 정책이 "다음에 어디로 가야 하는지" obs 로 명시 인지.
        """
        cps = self.track.checkpoints
        n_total = max(1, len(cps))   # 워프 A 포함된 동적 총 waypoint 수
        cps_hit = len(self._checkpoints_hit_in_order)
        cp_progress = min(1.0, cps_hit / n_total)

        if cps_hit < len(cps):
            next_wp = cps[cps_hit]
        else:
            next_wp = self.track.goal_center

        return observation.build(
            self.car, self.track,
            cp_progress=cp_progress,
            start_angle=self.start_angle,
            next_waypoint=next_wp,
        )

    def step(self, action):
        self.frames += 1

        # 1) 물리 (warp 중에도 호출 — 위치는 보간으로 덮어쓰지만 angle/speed 는 유지)
        self.car.update(action[0], action[1])

        # 2) 충돌 — 워프 immunity 동안은 무시 + A→B 보간 이동 (날아가는 효과).
        if self.car.warp_immunity > 0:
            self._step_warp_interp()
            collided = False
            # immunity 끝나는 frame 에 자동으로 cooldown 시작 — 워프 끝 위치가 다시
            # pad 영역으로 잡히는 무한 루프 차단 (cluster center 가 가까울 때).
            if self.car.warp_immunity == 0:
                self.car.warp_cooldown = 60   # 1초
        else:
            collided = collision.resolve(self.car, self.track)
            if self.car.warp_cooldown > 0:
                self.car.warp_cooldown -= 1

        # 2.5) 워프 판 — A 위 진입 시 *보간 워프 시작*.
        # immunity / cooldown 모두 0 일 때만 trigger.
        if self.car.warp_immunity == 0 and self.car.warp_cooldown == 0:
            pad_idx = self.track.warp_pad_at(self.car.x, self.car.y)
            if pad_idx == 0:   # A → B 단방향
                self._start_warp(self.track.warp_pads[1])

        # 3) 체크포인트 추적 — 순서대로(0 → 1 → ... → N-1) 통과해야 인정.
        # 어긋난 CP 는 *무시* (append 안 하고 보상 X). 사용자가 한 lap 안에서
        # 다시 정상 순서로 돌아오면 그때부터 다시 진행 가능.
        cp_idx = self.track.checkpoint_index_at(self.car.x, self.car.y)
        self._new_checkpoint_this_step = False
        if cp_idx is not None and cp_idx not in self._checkpoints_hit_in_order:
            expected_next = len(self._checkpoints_hit_in_order)
            if cp_idx == expected_next:
                self._checkpoints_hit_in_order.append(cp_idx)
                self._new_checkpoint_this_step = True
                total = len(self.track.checkpoints)
                print(f"[checkpoint] #{cp_idx} ({len(self._checkpoints_hit_in_order)}/{total})")
            else:
                # 순서 어긋남 (예: 1 통과 안 하고 2 진입). 첫 발견 시점만 로그.
                print(f"[checkpoint] X 순서 어긋남: #{cp_idx} (다음 기대: #{expected_next}) — 무시")

        # 4) Lap 검증:
        # (a) lap line 진입 (밖→안 transition)
        # (b) 모든 cp 통과 ← 출발선 까딱 버그 차단
        # (c) 정방향 진입 ← 역주행 인정 차단
        on_lap_line = self.track.is_goal(self.car.x, self.car.y)
        entering_lap_line = on_lap_line and not self._was_on_lap_line
        # 워프 A 포함 동적 waypoint 수 — 워프 트랙은 N_CHECKPOINTS 보다 1 큼.
        all_cps_hit = len(self._checkpoints_hit_in_order) >= len(self.track.checkpoints)
        forward_facing = _alignment(self.car.angle, self.start_angle) > 0.0   # 90° 이내

        lap_completed = entering_lap_line and all_cps_hit and forward_facing
        lap_frames = None
        if lap_completed:
            self.lap_count += 1
            self._lap_popup_frames = 120
            lap_frames = self.frames - self._lap_start_frame
            self._lap_start_frame = self.frames
            self._checkpoints_hit_in_order.clear()
            self.lap_times.append(lap_frames)
            self._last_lap_frames = lap_frames   # popup 표시용
            print(f"[lap] {self.lap_count}/{LAPS_TO_WIN}  ({lap_frames} frames, {lap_frames/60:.2f}s)")
        elif entering_lap_line and not all_cps_hit:
            print(f"[lap] X — cp 부족 ({len(self._checkpoints_hit_in_order)}/{len(self.track.checkpoints)})")
        elif entering_lap_line and not forward_facing:
            print(f"[lap] X — 역주행 진입")

        self._was_on_lap_line = on_lap_line
        if self._lap_popup_frames > 0:
            self._lap_popup_frames -= 1

        finished = self.lap_count >= LAPS_TO_WIN
        total_frames_for_finish = self.frames if finished else None
        terminated = finished
        if finished:
            print(f"[finish] {LAPS_TO_WIN} LAPS COMPLETE in {self.frames} frames ({self.frames/60:.2f}s)")

        # 5) Reward
        reward = self.reward_calc.compute(
            self.car,
            collided=collided,
            lap_completed=lap_completed,
            finished=finished,
            lap_frames=lap_frames,
            total_frames=total_frames_for_finish,
            track=self.pathfinder,
            new_checkpoint=self._new_checkpoint_this_step,
        )
        self._total_reward += reward

        obs = self._build_obs()
        truncated = self.frames > MAX_FRAMES
        info = {"collided": collided}
        return obs, reward, terminated, truncated, info

    # -------- 렌더 helpers --------
    def render(self, opponents=None, extra_overlay: dict = None):
        sensors = self.car.get_sensor_data(self.track)
        overlay = {
            "visited_cells": self.reward_calc.visited_cells,
            "cell_size": COVERAGE_CELL_SIZE,
            "frames": self.frames,
            "total_reward": self._total_reward,
            "lap_count": self.lap_count,
            "laps_total": LAPS_TO_WIN,
            "checkpoints_hit": set(self._checkpoints_hit_in_order),   # 미니맵 색 표시용
        }
        if self._lap_popup_frames > 0:
            POPUP_TOTAL = 120
            lap_sec = self._last_lap_frames / 60.0
            overlay["lap_popup"] = f"{self.lap_count}/{LAPS_TO_WIN}바퀴   {lap_sec:.2f}초"
            overlay["lap_popup_alpha"] = min(1.0, self._lap_popup_frames / POPUP_TOTAL)
        if extra_overlay:
            overlay.update(extra_overlay)
        self.renderer.render(self.car, self.track, sensors,
                             overlay=overlay, opponents=opponents)

    def pump_events(self):
        self.renderer.pump_events()

    def close(self):
        self.renderer.close()

    # -------- 디버그용 --------
    def _get_obs(self):
        """기존 호출자 (예: competition 의 AI 정규화) 호환."""
        return self._build_obs()

    # -------- 경주 진행도 (competition 순위/러버밴드용) --------
    def track_progress(self) -> float:
        """연속 트랙 진행도 = lap_count + (이번 lap 내 진행 0~1).

        한 lap 은 (N_CP + 1) 개 segment 로 분할: start→cp0→cp1→...→cp(N-1)→start.
        Segment 결정은 cps_hit (in-order 통과 수). Segment *안* 의 fraction 은
        **BFS path_distance** 기반 — 곡선 트랙에서도 정확.

        BFS 의 path_distance(car) = 골까지 도로 따라 거리. lap 전반엔 0 에서 max 로
        증가, 후반엔 max 에서 0 으로 감소. segment 안에서는 monotonic 이라 fraction
        계산 가능.
        """
        cps = self.track.checkpoints
        n_cp = len(cps) if cps else 0
        if n_cp == 0:
            return float(self.lap_count)

        cps_hit = len(self._checkpoints_hit_in_order)
        n_segs = n_cp + 1
        seg_lo = cps_hit / n_segs
        seg_hi = (cps_hit + 1) / n_segs

        # BFS 우선 (pathfinder 가능할 때). 없으면 직선 fallback (이전 동작).
        try:
            if self.pathfinder is not None:
                cur = self.pathfinder.path_distance(self.car.x, self.car.y)
                if cps_hit == 0:
                    prev_d = self.pathfinder.path_distance(*self.track.goal_center)
                else:
                    prev_d = self.pathfinder.path_distance(*cps[cps_hit - 1])
                if cps_hit < n_cp:
                    next_d = self.pathfinder.path_distance(*cps[cps_hit])
                else:
                    next_d = self.pathfinder.path_distance(*self.track.goal_center)

                # segment 안에서 BFS distance 변화: prev_d → next_d.
                # car 의 cur 가 그 사이 어디인지 = (prev_d - cur) / (prev_d - next_d)
                denom = prev_d - next_d
                if abs(denom) > 1e-3:
                    frac = (prev_d - cur) / denom
                    frac = max(0.0, min(1.0, frac))
                    seg_progress = seg_lo + (seg_hi - seg_lo) * frac
                    return self.lap_count + seg_progress
        except Exception:
            pass

        # Fallback — 직선 거리 (이전 구현).
        if cps_hit == 0:
            prev_wp = self.track.goal_center
            next_wp = cps[0]
        elif cps_hit < n_cp:
            prev_wp = cps[cps_hit - 1]
            next_wp = cps[cps_hit]
        else:
            prev_wp = cps[n_cp - 1]
            next_wp = self.track.goal_center
        d_prev = math.hypot(self.car.x - prev_wp[0], self.car.y - prev_wp[1])
        d_next = math.hypot(self.car.x - next_wp[0], self.car.y - next_wp[1])
        total = d_prev + d_next
        frac = 0.0 if total <= 1e-6 else d_prev / total
        frac = max(0.0, min(1.0, frac))
        lap_frac = (cps_hit + frac) / n_segs
        return self.lap_count + lap_frac

    def forward_alignment(self) -> float:
        """현재 차 진행방향과 맵 정방향의 dot product. -1..+1."""
        return _alignment(self.car.angle, self.start_angle)
