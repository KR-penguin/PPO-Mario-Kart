# Phase 4 코드 리뷰 — 학습 인프라

**범위**: `main.py` 전면 재작성, `requirements.txt` 신규
**목적**: PPO 학습을 실무 표준 인프라(Vec env, 정규화, 콜백, TensorBoard) 로 끌어올린다.

---

## A. 코드 흐름 / 의도

### 학습 (`train_ai`)
```
make_vec_env(RacingEnv, n_envs=4, SubprocVecEnv)
  └─ VecNormalize(norm_obs=True, norm_reward=True, clip_obs=10)
PPO(MlpPolicy, env, **PPO_KWARGS)
CheckpointCallback(save_freq=50K/N_ENVS, save_vecnormalize=True)
model.learn(total_timesteps=300_000)
model.save(MODEL_NAME)
env.save(VECNORM_FILE)
```

### 평가 (`test_ai`)
```
make_vec_env(RacingEnv, n_envs=1, DummyVecEnv)
  └─ VecNormalize.load(VECNORM_FILE) → training=False, norm_reward=False
PPO.load(MODEL_FILE, env=env)
predict → step → inner_env.render() 루프
```

### 매뉴얼 (`play_manual`)
- 변경 없음. 단일 `RacingEnv` 그대로.

### PPO 하이퍼파라미터
| Key | Value | 이유 |
|---|---|---|
| `learning_rate` | 3e-4 | sb3 zoo 의 안전한 기본값 |
| `n_steps` | 2048 | env 당 rollout 길이. 4envs × 2048 = 8192 transitions/rollout |
| `batch_size` | 64 | mini-batch SGD 크기 |
| `n_epochs` | 10 | rollout 데이터 재사용 횟수 |
| `gamma` | 0.99 | discount factor (긴 horizon) |
| `gae_lambda` | 0.95 | bias-variance balance |
| `clip_range` | 0.2 | PPO surrogate clip |
| `ent_coef` | 0.01 | 탐색 강화 (좁은 통로 초기 학습 도움) |
| `vf_coef` | 0.5 | value loss 비중 |
| `max_grad_norm` | 0.5 | gradient clipping (안정성) |

### 산출물
- `ppo_racing_model.zip` — 정책 + value net
- `vec_normalize.pkl` — obs/reward 정규화 통계 (test 시 필수)
- `tb_logs/` — TensorBoard 로그
- `checkpoints/` — 5만 step 마다 모델 + vec stats

### Smoke test 결과
- VecNormalize + PPO 모델 생성 성공
- 20 step rollout: reward signal 정상
  - step 1 / 7 / 15 / 20 에 새 셀 진입 → +5 점 정확히 추가
  - forward speed 증가 시 보상 단조 증가
  - 누적 보상 27.6 / 20 step

---

## B. 코드 품질

### 예외 처리
- `test_ai` 에서 모델/디렉토리 conflict, 모델 없음 케이스 분기.
- `_make_vec_eval_env` 에서 `VECNORM_FILE` 없으면 정규화 없이 동작 (학습 안 했을 때도 manual fallback).

### SOLID
- **SRP**:
  - `_make_vec_train_env` / `_make_vec_eval_env` 가 환경 생성 책임을 함수로 분리.
  - `train_ai`, `test_ai`, `play_manual` 가 각 모드 책임 분리.
- **OCP**: PPO 하이퍼파라미터를 `PPO_KWARGS` dict 로 모음 → 튜닝 시 한 곳만 수정.
- **DIP**: `_make_vec_train_env` 가 `SubprocVecEnv`, `_make_vec_eval_env` 가 `DummyVecEnv` 로 명시. 추후 `vec_env_cls` 를 인자로 받게 분리 가능 (지금은 단순함 우선).

### 네이밍
- `MODEL_FILE`, `VECNORM_FILE`, `TB_LOG_DIR`, `CHECKPOINT_DIR` — 상수 명확.
- `_make_vec_*_env` private prefix 로 의도 표현.

### 중첩 / 가독성
- 함수당 평균 ~15 줄. 가독성 양호.

### Why 주석
- `n_envs=4`, `ent_coef=0.01`, `VecNormalize.training=False` 등 비자명한 결정에 이유 주석.

### 성능
- SubprocVecEnv n_envs=4 → 학습 throughput ≈ 4배 (Windows spawn 오버헤드 감안 시 ~3배)
- VecNormalize 의 obs/reward 정규화 → PPO 가 다른 scale 의 입력에 둔감, 학습 안정성 ↑

### 보안 / 민감정보
- 없음. 로컬 파일 경로만.

### 테스트
- **권장**: `tests/test_train_smoke.py`
  - PPO + VecNormalize 빌드 가능한지
  - `learn(total_timesteps=1024)` 가 에러 없이 끝나는지
- 위에서 수동 smoke test 통과 확인.

### 스타일
- 기존 sb3 example 스타일 따름.

---

## C. Critical Path

### 학습 효율 (가장 중요)
- 🟢 **n_envs=4** → 학습 시간 ~1/4 (이론치)
- 🟢 **VecNormalize** → reward scale 자동 정규화로 PPO 안정성 ↑
- 🟢 **CheckpointCallback** → 학습 중단 시에도 마지막 체크포인트로 복귀 가능
- 🟢 **TensorBoard** → `ep_rew_mean`, `policy_loss`, `value_loss`, `entropy_loss`, `explained_variance` 추적 가능

### 데이터 정합성
- 🟡 **VecNormalize 의 stats 보존이 중요**: 학습 시 모은 obs/reward 분포 통계를 test 시 그대로 써야 정책이 같은 분포 가정하에 동작. `env.save(VECNORM_FILE)` 누락하면 test 결과 무용지물.
- 🟡 **SubprocVecEnv 가 Windows 에서 spawn 기반**: Track image 의 pygame.image.load 가 자식 프로세스 마다 발생. 첫 rollout 이 느릴 수 있음.

### 성능
- 학습 중 메모리: PPO rollout buffer = `n_envs × n_steps × (obs_dim + 4) × 4byte` ≈ 600KB. 무시 가능.
- 디스크: 체크포인트 ~150KB each × 6 (300K/50K) ≈ 1MB. OK.

### 보안
- 없음.

---

## D. 새 라이브러리 / 학습 포인트 (JIT)

새로 도입된 sb3 컴포넌트 — `공부.md` 와 매핑:

| 컴포넌트 | 공부.md 단계 | 핵심 |
|---|---|---|
| `make_vec_env`, `SubprocVecEnv`, `DummyVecEnv` | 7, 8 | 병렬 환경. SubprocVecEnv 는 OS 프로세스 분리, DummyVecEnv 는 단일 프로세스 |
| `VecNormalize` | 8 | running mean/std 로 obs/reward 정규화. train/eval 시 다르게 동작 |
| `CheckpointCallback` | 8 | 학습 중간 모델 저장. `save_vecnormalize=True` 로 stats 도 같이 |
| `tensorboard_log` | 11 | learn() 자동 로깅. CLI: `tensorboard --logdir tb_logs` |
| PPO 하이퍼파라미터 | 4 | clip_range, ent_coef, gae_lambda 등의 의미 |

---

## E. 리팩토링 / 개선
1. **`PPO_KWARGS` 를 별도 파일** (`config_train.py`) 로 분리 가능. 지금은 한 파일 OK.
2. **EvalCallback 추가** — 별도 평가 env 에서 N step 마다 정책 평가 → best model 저장. 학습 잘 되는지 모니터링에 좋음. (필요해지면 추가)
3. **CLI argparse** — `python main.py --mode train --timesteps 500000` 같은 인터페이스. 지금은 `MODE` 상수 변경.
4. **CUDA 활용 여부** — sb3 가 자동 감지. PPO 같은 작은 모델은 CPU 가 더 빠를 수도. 학습 시 `device='cpu'` 명시 가능.

---

## F. 사용자 직접 작업 / 검토

### 너가 해야 하는 것
1. **의존성 설치**:
   ```powershell
   pip install -r requirements.txt
   ```
   (이미 사용 중이라면 `tensorboard` 만 추가 설치 가능)

2. **학습 실행**:
   ```powershell
   # main.py 의 MODE = "train" 으로 바꾼 후
   python main.py
   ```
   - 약 10~20분 (CPU 기준, n_envs=4)

3. **TensorBoard 로 학습 모니터링** (학습과 별도 터미널):
   ```powershell
   tensorboard --logdir tb_logs
   # 브라우저에서 http://localhost:6006
   ```
   - 봐야 할 지표:
     - `rollout/ep_rew_mean`: 우상향 추세면 학습 진행 중
     - `train/explained_variance`: 0~1 사이로 가야 critic 잘 학습됨
     - `train/policy_loss`, `train/value_loss`: 안정적 감소
     - `train/entropy_loss`: 너무 빨리 0 으로 떨어지면 조기 수렴

4. **테스트**:
   ```powershell
   # MODE = "test"
   python main.py
   ```
   - 학습 끝난 모델로 주행 시연. 골 도달하는지 확인.

5. **잔존 `ppo_racing_model/` 디렉토리** (Phase 1 hotfix 에서 언급) 가 남아있으면 다음 학습 시 충돌은 안 나지만, 깔끔하게 제거 권장:
   ```powershell
   Remove-Item -Recurse -Force ppo_racing_model
   ```

### 결정/검토
- 학습 곡선 보고 안 되는 경우 알려주면 하이퍼파라미터 / 보상 가중치 튜닝.

---

## 변경 파일
- `main.py` (전면 재작성)
- `requirements.txt` (신규)
