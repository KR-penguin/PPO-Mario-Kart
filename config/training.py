# config/training.py
"""학습 관련 경로 + PPO 하이퍼파라미터.

tensorboard_log 는 train 모드 시 동적으로 (tensorboard 미설치면 None).
"""

# ---------- 산출물 경로 ----------
MODEL_NAME = "ppo_racing_model"
MODEL_FILE = f"{MODEL_NAME}.zip"
VECNORM_FILE = "vec_normalize.pkl"
CHECKPOINT_DIR = "./checkpoints"
TB_LOG_DIR = "./tb_logs"

# ---------- 학습 설정 ----------
N_ENVS = 4
TOTAL_TIMESTEPS = 1_000_000

# PPO 하이퍼파라미터 (sb3 zoo continuous-control 기본 + 본 프로젝트 튜닝)
PPO_KWARGS = dict(
    learning_rate=3e-4,
    n_steps=2048,
    batch_size=64,
    n_epochs=10,
    gamma=0.99,
    gae_lambda=0.95,
    clip_range=0.2,
    ent_coef=0.01,
    vf_coef=0.5,
    max_grad_norm=0.5,
    verbose=1,
)
