# config/training.py
"""학습 관련 경로 + PPO 하이퍼파라미터.

tensorboard_log 는 train 모드 시 동적으로 (tensorboard 미설치면 None).
"""
import os


# ---------- 산출물 경로 ----------
MODEL_NAME = "ppo_racing_model"
MODEL_FILE = f"{MODEL_NAME}.zip"
VECNORM_FILE = "vec_normalize.pkl"
CHECKPOINT_DIR = "./checkpoints"
TB_LOG_DIR = "./tb_logs"


# ---------- AI 난이도 슬롯 (Phase 8-F) ----------
# 2M timestep 학습 기준 분포. hard = 학습 끝 시점이라 ppo_racing_model.zip 과
# 동일 정책 + 동일 vec_normalize stats — AI 주행 모드와 경쟁의 hard 가 일치.
# easy/medium 은 충분히 학습된 중간 지점 (400k 같은 너무 초반은 주행 자체 불안정).
AI_SLOTS_DIR = "assets/ai"
AI_SLOTS = {
    "easy":     800_000,    # 40% 학습 — 주행은 되지만 코너 미흡
    "medium": 1_400_000,    # 70% 학습 — 안정적
    "hard":   2_000_000,    # 100% — 최종 모델
}

# ---------- 슬롯 runtime 설정 (competition 6인전) ----------
# 난이도 차이는 *학습 step 차이* (400k/700k/950k) 자체로만 만든다.
# speed_factor / rubber_band 등 인위적 보정은 사용자 요청으로 제거.
# deterministic=False 가 stochastic policy 사용 → 같은 obs 도 sampling 으로 다양한 action,
# 5 AI 가 서로 다른 궤적을 가짐 (충돌 회피 + 보기 좋음).
AI_SLOT_RUNTIME = {
    "easy":   {"deterministic": False},
    "medium": {"deterministic": False},
    "hard":   {"deterministic": False},
}

# 경쟁 모드 한정 — AI 차의 최고 속도 = MAX_SPEED * 이 배율.
# throttle 만 줄이면 steady-state 가 여전히 MAX_SPEED cap 위라 효과 없음 → speed 직접 cap.
COMPETITION_AI_SPEED_CAP = 0.8


# ---------- 학습 병렬도 (Phase 8-H) ----------
# 자동 산정: cpu // 2 (하이퍼스레딩 고려) 를 4..16 범위로 클램프.
# 16 상한: PPO 권장 범위 + IPC overhead 가 throughput 향상을 잠식하기 시작.
# 4 하한: ent_coef 0.01 의 탐험 분산이 너무 좁아지지 않게.
#
# 환경변수 RACING_N_ENVS 로 강제 override 가능 (실험 / 디버깅용).
def _auto_n_envs() -> int:
    override = os.environ.get("RACING_N_ENVS")
    if override:
        try:
            n = int(override)
            return max(1, min(64, n))
        except ValueError:
            print(f"[training] RACING_N_ENVS={override!r} 파싱 실패 → 자동 산정")
    cpu = os.cpu_count() or 4
    return max(4, min(16, cpu // 2))


N_ENVS = _auto_n_envs()
TOTAL_TIMESTEPS = 2_000_000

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
