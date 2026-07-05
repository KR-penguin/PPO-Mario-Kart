# modes/train.py
"""PPO 학습 모드. long-running 이라 pause 불가능 — 끝까지 또는 Ctrl+C.

Phase 8-H: SubprocVecEnv start_method="spawn" 명시 (Windows 호환).
N_ENVS 는 config/training.py 가 cpu 코어 수 기반으로 자동 산정.
"""
import os
import time
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import CheckpointCallback
from stable_baselines3.common.env_util import make_vec_env
from stable_baselines3.common.vec_env import SubprocVecEnv, VecNormalize

from config.training import (
    MODEL_NAME, MODEL_FILE, VECNORM_FILE, CHECKPOINT_DIR, TB_LOG_DIR,
    N_ENVS, TOTAL_TIMESTEPS, PPO_KWARGS,
)
from game import RacingEnv


def _make_vec_train_env(map_name: str | None = None) -> VecNormalize:
    """Vec env factory.
    start_method="spawn": Windows 기본 + macOS 권장. fork 보다 시작 느리지만 안전.
    map_name 지정 시 worker 들도 그 트랙 사용 (SubprocVecEnv 는 새 프로세스라 session 안 공유).
    """
    # enable_audio_cues=False: 학습 worker 들이 워프 진입 시 SFX 재생 막음.
    # 12 worker × 빈번한 워프 = SFX 폭탄 → 절대 안 됨.
    env_kwargs = {"random_spawn": True, "enable_audio_cues": False}
    if map_name is not None:
        env_kwargs["map_name"] = map_name
    venv = make_vec_env(
        RacingEnv,
        n_envs=N_ENVS,
        vec_env_cls=SubprocVecEnv,
        vec_env_kwargs={"start_method": "spawn"},
        env_kwargs=env_kwargs,
    )
    return VecNormalize(venv, norm_obs=True, norm_reward=True, clip_obs=10.0)


def train_ai(screen=None, clock=None, device=None, map_name: str | None = None) -> str:
    # tensorboard 동적 감지
    try:
        import tensorboard  # noqa: F401
        tb_dir = TB_LOG_DIR
    except ImportError:
        print("[info] tensorboard 미설치 → 학습 로그 비활성. (pip install tensorboard)")
        tb_dir = None

    kwargs = dict(PPO_KWARGS, tensorboard_log=tb_dir)

    cpu = os.cpu_count() or "?"
    track_label = map_name if map_name is not None else "(session default)"
    print(f"[mode] train — n_envs={N_ENVS} (cpu={cpu}), total_timesteps={TOTAL_TIMESTEPS:,}, track={track_label}")
    print(f"   TensorBoard: tensorboard --logdir {tb_dir}")

    # 예상 소요 시간 (대략):
    # subprocess IPC + PPO update overhead 포함, env 당 ~125 steps/sec 가정.
    # (이전 1M 학습 실측 ~1500 steps/sec total → per-env ~125 @ n_envs=12)
    est_per_env = 125
    est_sec = TOTAL_TIMESTEPS / max(1, N_ENVS * est_per_env)
    est_min = est_sec / 60
    print(f"   예상 소요 시간: 약 {est_min:.0f}분 (n_envs={N_ENVS} × ~{est_per_env} steps/s/env)")
    print(f"      참고 (2M timestep): 4 cpu ~67분, 16 cpu ~33분, 24 cpu ~22분")

    os.makedirs(CHECKPOINT_DIR, exist_ok=True)

    env = _make_vec_train_env(map_name=map_name)
    model = PPO("MlpPolicy", env, **kwargs)

    # 트랙별로 분리 저장 — name_prefix 에 map_name 포함. 다른 트랙 학습이 서로 덮어쓰지 않음.
    from modes.ai_loader import checkpoint_name_prefix
    track_for_prefix = map_name or "default"
    checkpoint_cb = CheckpointCallback(
        save_freq=max(50_000 // N_ENVS, 1),
        save_path=CHECKPOINT_DIR,
        name_prefix=checkpoint_name_prefix(track_for_prefix),
        save_vecnormalize=True,
    )

    start_t = time.time()
    model.learn(total_timesteps=TOTAL_TIMESTEPS, callback=checkpoint_cb)
    elapsed = time.time() - start_t

    model.save(MODEL_NAME)
    env.save(VECNORM_FILE)
    avg_fps = TOTAL_TIMESTEPS / elapsed if elapsed > 0 else 0
    print(f"[done] 학습 완료. 모델={MODEL_FILE}, vec stats={VECNORM_FILE}")
    print(f"   소요 {elapsed:.1f}s — 평균 {avg_fps:.0f} steps/sec (n_envs={N_ENVS})")
    env.close()

    # Phase 8-F: 학습된 체크포인트에서 난이도 슬롯 자동 추출 (assets/ai/).
    # 트랙별 슬롯 — `<map>_easy.zip` 같은 이름으로. start_t 로 이번 학습 zip 만 사용.
    from modes.ai_loader import export_slots
    print(f"[slots] AI 난이도 슬롯 export 중 ({track_for_prefix})...")
    export_slots(map_name=track_for_prefix, verbose=True, min_mtime=start_t)

    return "menu"
