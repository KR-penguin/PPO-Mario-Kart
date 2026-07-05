# Phase 8-H 코드 리뷰 — Multiprocessing 학습 가속

**변경 파일**: `config/training.py`, `modes/train.py`, `tests/test_training_config.py` (신규)
**테스트**: 52 passed (기존 47 + 신규 5)

---

## A. 코드 흐름 / 의도

### Before
```python
N_ENVS = 4    # 하드코딩
SubprocVecEnv(...)   # start_method 미지정 → 플랫폼 기본 (Windows=spawn, Linux=fork)
```

### After
```python
def _auto_n_envs() -> int:
    override = os.environ.get("RACING_N_ENVS")   # 디버깅 override
    if override:
        return clamp(int(override), 1, 64)
    cpu = os.cpu_count() or 4
    return max(4, min(16, cpu // 2))

N_ENVS = _auto_n_envs()

# train.py
SubprocVecEnv 호출에 vec_env_kwargs={"start_method": "spawn"} 명시 → 명시적 + 플랫폼 안정성
```

### 자동 산정 정책
| cpu | n_envs (cpu // 2, clamp 4..16) | 비고 |
|-----|-------------------------------|------|
| 2   | 4 | 하한 |
| 4   | 4 | 하한 |
| 8   | 4 | 하한 |
| 16  | 8 | 정비례 |
| 24  | 12 | (이 시스템) |
| 32  | 16 | 상한 |
| 64  | 16 | 상한 (PPO 권장 범위 끝) |

### 학습 로그 추가
```
[mode] train — n_envs=12 (cpu=24), total_timesteps=1000000
...
[done] 학습 완료. ...
   소요 1845.3s — 평균 542 steps/sec (n_envs=12)
```

---

## B. 코드 품질

### SOLID
- **OCP**: 환경변수 `RACING_N_ENVS` 로 코드 수정 없이 실험 가능.
- **단일 책임**: `_auto_n_envs()` 가 산정만 담당 — clamp + override + fallback 한 함수.

### 예외 처리
- `RACING_N_ENVS=abc` 같은 invalid → ValueError catch → 자동 산정 fallback + 경고 출력.
- `os.cpu_count()` 가 `None` 반환 시 (드물지만) → 4 fallback.

### 네이밍
- `RACING_N_ENVS` (env var) — 프로젝트 prefix
- `_auto_n_envs` (private, 함수형)

### 중복 / 가독성
- 산정 로직이 한 곳 (`config/training.py`). train.py 는 import 만.
- clamp 가 `max(4, min(16, ...))` 패턴 — 충분히 짧아서 함수화 X.

### 보안
- 환경변수는 dev 가 의도적으로 설정. 외부 입력 X.
- 클램프 상한 64 — 메모리 폭주 방지.

### 테스트 (신규 5)
- bound 검증
- env var override
- override 클램프 (9999 → 64, 0 → 1)
- invalid 파싱 시 fallback
- cpu_count monkeypatch 로 다양한 값 검증

---

## C. Critical Path

### 학습 속도 (예상)
- 이전: `n_envs=4` (4 process) → 단일 시스템에서 약 ~250 steps/sec 추정
- 이후: `n_envs=12` (이 시스템, 24 cpu) → 약 ~600-800 steps/sec 추정 (2.5~3× 가속)
- 실제 측정값은 학습 1회 완료 후 console 로그에 출력
- **주의**: throughput 향상 != 학습 품질 향상. 같은 timestep 수면 같은 학습 수준 (병렬도가 더 많은 다양성 제공 정도).

### Windows 호환
- `start_method="spawn"` 명시: pickling 안정성 보장 (fork 가 Windows 에 없고, macOS 에서 비추천).
- `RacingEnv` 자체는 pickleable: pygame surface 가 worker 에서 lazy load 됨 (track.load() 가 첫 step 에서).

### 메모리
- env 하나당 ~50-100MB 추정 (track surface + BFS distance map + 작은 numpy 배열).
- n_envs=12 → ~600-1200MB. 시스템 8GB+ 면 안전.
- 더 큰 트랙 PNG 사용 시 메모리 비례 증가.

### Backward compat
- 모델 호환성 무영향 — 학습 자체는 같은 PPO 알고리즘.
- VecNormalize stats: n_envs 가 바뀌어도 통계 자체는 동일 구조.

---

## D. 새 라이브러리 / 학습 포인트

- 신규 라이브러리 X.
- 학습 포인트: **SubprocVecEnv start_method 의 의미** (공부.md 차후 보강 가능).
  - `fork` (Linux 전용): 빠름, 메모리 공유 (COW).
  - `spawn` (Windows/macOS): 새 Python 인터프리터 시작, 모든 객체 pickle 전송. 안전.
  - `forkserver` (Linux only): fork + spawn 중간.

---

## E. 리팩토링 / 개선 잔여

1. **n_steps 동적 조정**: 현재 n_steps=2048 고정. n_envs=16 일 때 rollout=32768 (큰 batch).
   더 빠른 update 원하면 n_steps=512 로 줄여 rollout=8192 유지. 학습 안정성과 trade-off 측정 후 결정.
2. **DummyVecEnv 옵션**: n_envs 작을 때 (CI / 디버그) SubprocVecEnv 의 IPC overhead 가 비효율.
   `RACING_VEC_CLS=dummy` 같은 환경변수로 선택 가능하게 확장 검토.
3. **GPU 사용**: torch 가 CUDA 자동 감지. 본 시스템 GPU 가 있으면 PPO 의 policy update 가 GPU 로 — 추가 가속.

---

## F. 사용자 직접 작업 / 검토

1. **학습 실행 (속도 측정)**:
   ```powershell
   python main.py
   ```
   메뉴 → AI 학습 → 로그에서 `n_envs=12 (cpu=24)` 확인, 학습 끝에 `평균 ??? steps/sec` 출력.
   - 이전 4-env 학습이 끝나는 데 ~70분 추정 → 이후 ~25-30분 예상.

2. **환경변수 실험 (선택)**:
   ```powershell
   $env:RACING_N_ENVS = "16"
   python main.py
   # 또는
   $env:RACING_N_ENVS = "8"
   ```

3. **테스트**: `pytest tests/` → 52 passed.

다음 단계: 8-F (AI 학습 슬롯 — easy/medium/hard).
