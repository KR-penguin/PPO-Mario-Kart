# game/env.py
"""RacingEnv (gym.Env). step() 가 collision/observation/reward 모듈에 위임.
- 충돌: game.collision.resolve(car, track) → collided
- obs: game.observation.build(car, track)
- reward: rewards.RewardCalculator.compute(...)
- lap counter: env 안에 hysteresis 로 직접 관리 (Track 도, Calculator 도 lap 모름)
"""
import random
import gymnasium as gym
from gymnasium import spaces
import numpy as np

from config.physics import MAX_FRAMES
from config.game import RAY_COUNT, LAPS_TO_WIN
from config.reward import COVERAGE_CELL_SIZE

from game.car import Car
from game.track import Track
from game.pathfinder import Pathfinder
from game import collision, observation
from rewards import RewardCalculator


class RacingEnv(gym.Env):
    """단일 차 racing 환경. opponents 는 외부에서 별도 RacingEnv 인스턴스로."""

    def __init__(self, random_spawn: bool = False,
                 track_path: str = "assets/tracks/track.png"):
        super().__init__()
        self.random_spawn = random_spawn

        self.action_space = spaces.Box(low=-1.0, high=1.0, shape=(2,), dtype=np.float32)
        self.observation_space = spaces.Box(
            low=-1.0, high=1.0,
            shape=(4 + RAY_COUNT + 3,),
            dtype=np.float32,
        )

        self.car = Car()
        self.track = Track(track_path)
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

    # -------- gym API --------
    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.car.reset()

        # Random spawn (학습용). 도로 위 random cell + rejection sampling.
        if self.random_spawn:
            cells = self.pathfinder.walkable_cells
            jitter = COVERAGE_CELL_SIZE // 4
            for _ in range(30):
                cx, cy = random.choice(cells)
                sx = float(cx + random.uniform(-jitter, jitter))
                sy = float(cy + random.uniform(-jitter, jitter))
                if not self.track.is_off_track(sx, sy):
                    self.car.x = sx
                    self.car.y = sy
                    self.car.angle = random.uniform(0.0, 360.0)
                    self.car.prev_x = sx
                    self.car.prev_y = sy
                    break

        self.frames = 0
        self._total_reward = 0.0
        self.lap_count = 0
        self._lap_popup_frames = 0
        self._lap_start_frame = 0
        self._was_on_lap_line = self.track.is_goal(self.car.x, self.car.y)
        self.reward_calc.reset()
        return observation.build(self.car, self.track), {}

    def step(self, action):
        self.frames += 1

        # 1) 물리
        self.car.update(action[0], action[1])

        # 2) 충돌 (substep sliding)
        collided = collision.resolve(self.car, self.track)

        # 3) Lap 카운터 (밖→안 transition 시 +1)
        on_lap_line = self.track.is_goal(self.car.x, self.car.y)
        lap_completed = on_lap_line and not self._was_on_lap_line
        lap_frames = None
        if lap_completed:
            self.lap_count += 1
            self._lap_popup_frames = 120
            lap_frames = self.frames - self._lap_start_frame
            self._lap_start_frame = self.frames
            print(f"[lap] {self.lap_count}/{LAPS_TO_WIN}  ({lap_frames} frames, {lap_frames/60:.2f}s)")
        self._was_on_lap_line = on_lap_line
        if self._lap_popup_frames > 0:
            self._lap_popup_frames -= 1

        finished = self.lap_count >= LAPS_TO_WIN
        total_frames_for_finish = self.frames if finished else None
        terminated = finished
        if finished:
            print(f"[finish] {LAPS_TO_WIN} LAPS COMPLETE in {self.frames} frames ({self.frames/60:.2f}s)")

        # 4) Reward
        reward = self.reward_calc.compute(
            self.car,
            collided=collided,
            lap_completed=lap_completed,
            finished=finished,
            lap_frames=lap_frames,
            total_frames=total_frames_for_finish,
            track=self.pathfinder,   # PathDistanceShaping 이 path_distance 호출
        )
        self._total_reward += reward

        obs = observation.build(self.car, self.track)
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
        }
        if self._lap_popup_frames > 0:
            POPUP_TOTAL = 120
            overlay["lap_popup"] = f"LAP {self.lap_count}/{LAPS_TO_WIN}"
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
        """기존 호출자(예: competition 의 AI 정규화) 호환."""
        return observation.build(self.car, self.track)
