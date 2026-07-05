# modes/test_mode.py
"""학습된 PPO 모델로 자율 주행 시연. ESC/Start 로 메뉴 복귀."""
import os
from stable_baselines3 import PPO
from stable_baselines3.common.env_util import make_vec_env
from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize

from config.training import MODEL_NAME, MODEL_FILE, VECNORM_FILE
from game import RacingEnv
from modes.game_loop import handle_frame_chrome


USE_DETERMINISTIC = False  # 학습 직후엔 stochastic 이 좁은 통로 더 잘 통과


def _make_vec_eval_env() -> VecNormalize:
    venv = make_vec_env(RacingEnv, n_envs=1, vec_env_cls=DummyVecEnv)
    if os.path.isfile(VECNORM_FILE):
        venv = VecNormalize.load(VECNORM_FILE, venv)
        venv.training = False
        venv.norm_reward = False
    else:
        venv = VecNormalize(venv, norm_obs=False, norm_reward=False)
    return venv


def test_ai(screen, clock, device) -> str:
    if os.path.isdir(MODEL_NAME) and not os.path.isfile(MODEL_FILE):
        print(f"[!] '{MODEL_NAME}' 디렉토리만 존재. 삭제 후 train 실행 권장.")
        return "menu"
    if not os.path.isfile(MODEL_FILE):
        print(f"[!] 모델({MODEL_FILE})이 없습니다. 먼저 train.")
        return "menu"

    print("[mode] test")
    env = _make_vec_eval_env()
    model = PPO.load(MODEL_FILE, env=env)

    inner_venv = env.venv if isinstance(env, VecNormalize) else env
    inner_env = inner_venv.envs[0]

    obs = env.reset()
    while True:
        chrome = handle_frame_chrome(device, screen, clock)
        if chrome != "continue":
            return chrome

        action, _ = model.predict(obs, deterministic=USE_DETERMINISTIC)
        obs, rewards, dones, infos = env.step(action)
        inner_env.render()
        if dones[0]:
            obs = env.reset()
