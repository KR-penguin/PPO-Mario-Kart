# modes/competition.py
"""사용자 vs 학습 AI 1:1 경주.
- 카운트다운 3-2-1-Go!
- 5바퀴 먼저 채우는 쪽이 승리 (사용자 우대)
- 승리 → confetti, 패배 → 어두운 정적 화면
"""
import os
import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.env_util import make_vec_env
from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize

from config.training import MODEL_FILE, VECNORM_FILE
from game import RacingEnv
from modes.game_loop import handle_frame_chrome, RumbleCooldown
from rendering import Celebration


AI_COLOR = (255, 220, 30)   # 노랑 PNG. 매핑에 있어서 결과 떠도 색 그대로 유지.

COUNTDOWN_SCHEDULE = [("3", 60), ("2", 60), ("1", 60), ("Go!", 30)]


def _load_normalizer():
    """학습 시 사용한 VecNormalize stats 만 빌려와 AI obs 정규화에 사용."""
    dummy = DummyVecEnv([lambda: RacingEnv()])
    vn = VecNormalize.load(VECNORM_FILE, dummy)
    vn.training = False
    rms = vn.obs_rms
    clip = float(vn.clip_obs)
    eps = float(vn.epsilon)

    def normalize(obs: np.ndarray) -> np.ndarray:
        return np.clip(
            (obs - rms.mean) / np.sqrt(rms.var + eps),
            -clip, clip,
        ).astype(np.float32)
    return normalize


def play_competition(screen, clock, device) -> str:
    if not os.path.isfile(MODEL_FILE):
        print(f"[!] 모델({MODEL_FILE}) 없음. 먼저 train.")
        return "menu"
    if not os.path.isfile(VECNORM_FILE):
        print(f"[!] VecNormalize stats 없음. 다시 train.")
        return "menu"

    print("[mode] competition")

    user_env = RacingEnv()
    user_env.reset()
    ai_env = RacingEnv()
    ai_env.reset()

    normalize_obs = _load_normalizer()
    model = PPO.load(MODEL_FILE)

    result = None
    countdown_idx = 0
    countdown_frame = 0
    rumble = RumbleCooldown()
    celebration = Celebration()

    def restart():
        nonlocal countdown_idx, countdown_frame, result
        user_env.reset()
        ai_env.reset()
        result = None
        countdown_idx = 0
        countdown_frame = 0
        celebration.frames_left = 0

    # 초기 한 frame 렌더 (창 + lap line 표시)
    user_env.render(opponents=[(ai_env.car, AI_COLOR)])

    while True:
        chrome = handle_frame_chrome(device, screen, clock)
        if chrome != "continue":
            return chrome

        # 결과 후 R/B 로 재시작
        if result is not None and device.is_reset_pressed():
            restart()

        # 카운트다운 진행 (in_countdown 동안 step skip)
        in_countdown = countdown_idx < len(COUNTDOWN_SCHEDULE)
        countdown_text = None
        if in_countdown:
            countdown_text, duration = COUNTDOWN_SCHEDULE[countdown_idx]
            countdown_frame += 1
            if countdown_frame >= duration:
                countdown_idx += 1
                countdown_frame = 0

        if (not in_countdown) and result is None:
            # 사용자 step
            action = device.get_action()
            _, _, user_term, _, user_info = user_env.step(action)
            rumble.trigger_if_collided(user_info, device)

            # AI step
            ai_obs_raw = ai_env._get_obs()
            ai_obs_norm = normalize_obs(ai_obs_raw).reshape(1, -1)
            ai_action_arr, _ = model.predict(ai_obs_norm, deterministic=False)
            _, _, ai_term, ai_trunc, _ = ai_env.step(ai_action_arr[0])

            # 결과 판정 (동시 도달 시 사용자 우대)
            if user_term:
                result = "user"
                celebration.start("YOU WIN!", color=(80, 240, 130), style="victory")
            elif ai_term:
                result = "ai"
                celebration.start("YOU LOSE", color=(220, 220, 220), style="defeat")
            elif ai_trunc:
                ai_env.reset()

        # 렌더링 — overlay 우선순위: celebration > result banner > countdown
        opponents = [(ai_env.car, AI_COLOR)]
        extra: dict = {}
        if celebration.active:
            extra["celebration"] = celebration
        elif result:
            extra["result"] = result
        elif countdown_text is not None:
            extra["countdown"] = countdown_text
        user_env.render(opponents=opponents, extra_overlay=extra or None)
