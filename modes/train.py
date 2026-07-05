# modes/train.py
"""PPO 학습 모드. long-running 이라 pause 불가능 — 끝까지 또는 Ctrl+C."""
import os
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import CheckpointCallback
from stable_baselines3.common.env_util import make_vec_env
from stable_baselines3.common.vec_env import SubprocVecEnv, VecNormalize

from config.training import (
    MODEL_NAME, MODEL_FILE, VECNORM_FILE, CHECKPOINT_DIR, TB_LOG_DIR,
    N_ENVS, TOTAL_TIMESTEPS, PPO_KWARGS,
)
from game import RacingEnv


def _make_vec_train_env() -> VecNormalize:
    venv = make_vec_env(
        RacingEnv,
        n_envs=N_ENVS,
        vec_env_cls=SubprocVecEnv,
        env_kwargs={"random_spawn": True},
    )
    return VecNormalize(venv, norm_obs=True, norm_reward=True, clip_obs=10.0)


def train_ai(screen=None, clock=None, device=None) -> str:
    # tensorboard 동적 감지
    try:
        import tensorboard  # noqa: F401
        tb_dir = TB_LOG_DIR
    except ImportError:
        print("[info] tensorboard 미설치 → 학습 로그 비활성. (pip install tensorboard)")
        tb_dir = None

    kwargs = dict(PPO_KWARGS, tensorboard_log=tb_dir)

    print(f"[mode] train — n_envs={N_ENVS}, total_timesteps={TOTAL_TIMESTEPS}")
    print(f"   TensorBoard: tensorboard --logdir {tb_dir}")
    os.makedirs(CHECKPOINT_DIR, exist_ok=True)

    env = _make_vec_train_env()
    model = PPO("MlpPolicy", env, **kwargs)

    checkpoint_cb = CheckpointCallback(
        save_freq=max(50_000 // N_ENVS, 1),
        save_path=CHECKPOINT_DIR,
        name_prefix=MODEL_NAME,
        save_vecnormalize=True,
    )

    model.learn(total_timesteps=TOTAL_TIMESTEPS, callback=checkpoint_cb)
    model.save(MODEL_NAME)
    env.save(VECNORM_FILE)
    print(f"[done] 학습 완료. 모델={MODEL_FILE}, vec stats={VECNORM_FILE}")
    env.close()
    return "menu"
