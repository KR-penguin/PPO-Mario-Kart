# Phase 2 코드 리뷰 — 보상 함수 재설계 + Coverage

**범위**: `reward.py` 신규, `config.py` 보상 상수, `racing_env.py` step 보상 위임
**목적**: 실무 표준 reward shaping 으로 학습 신호를 강화. PPO 가 "트랙을 따라 멀리 가야 보상이 누적된다" 는 신호를 받게 한다.

---

## A. 코드 흐름 / 의도

### `reward.py` — `RewardCalculator` (Strategy)
```
compute(car, collided, reached_goal) → float
  1) Forward speed:  max(0, speed)/MAX_SPEED * W_FWD
  2) Coverage:       새 그리드 셀(32px) 방문 시 + W_COV
  3) Wall penalty:   collided 면 W_WALL (음수)
  4) Living cost:    매 프레임 W_LIVE (음수)
  5) Goal:           reached_goal 이면 W_GOAL
```

### `racing_env.RacingEnv.step()`
- 충돌 판정 후 `collided = fully_blocked or x_partial or y_partial`
- `reached_goal = is_goal(...)`
- `reward = self.reward_calc.compute(self.car, collided=..., reached_goal=...)`
- 골 시 `terminated=True` (기존 동일)

### `config.py` — 가중치 상수
| 상수 | 값 | 의미 |
|---|---|---|
| `REWARD_FORWARD_SPEED` | 1.0 | 정규화된 전진 속도에 곱하는 가중치 |
| `REWARD_WALL_PENALTY` | -0.5 | 벽 충돌 1프레임당 |
| `REWARD_COVERAGE_NEW` | 5.0 | 새 그리드 셀 방문 보상 |
| `REWARD_LIVING_COST` | -0.01 | 매 프레임 |
| `REWARD_GOAL` | 1000.0 | 도달 보상 |
| `COVERAGE_CELL_SIZE` | 32 | 한 셀 픽셀 크기 |

---

## B. 코드 품질

### 예외 처리
- `RewardCalculator` 는 상태 reset 누락에 robust: `_visited` 가 `reset()` 안 호출되어도 set 이라 기본 동작은 함.
- 다만 reset 안 부르면 에피소드 간 visited 가 누적되어 새 셀이 안 생김 → Env 의 `reset()` 에서 반드시 호출 (구현됨).

### SOLID
- **SRP**: 보상 계산이 Env 에서 빠짐. step() 가 깔끔해짐.
- **OCP**: 새 보상 항목(예: 중심선 거리, 각속도 페널티) 추가 시 `RewardCalculator.compute` 만 손대면 됨. Env 는 그대로.
- **DIP**: Env 는 `RewardCalculator` 의 인터페이스(`reset`, `compute`)에만 의존. 다른 보상 전략(예: 수동 체크포인트 기반) 으로 교체 가능.

### 중복 / 네이밍 / 중첩
- 중복 없음. 함수 짧음(`compute` 25 줄).
- 네이밍: `_visited`, `_cell`, `compute` 명확.
- 중첩 1단.

### Why 주석
- `reward.py` 상단 docstring 에 "왜 분리했는가", 각 항목 의도 명시.

### 성능
- `compute` 는 set 조회(O(1)) + 산술 몇 번 → 매 step 비용 무시할 수준.
- `_visited` set 크기 상한 = 트랙 면적 / 32² ≈ 750 개. 메모리 OK.

### 보안 / 민감정보
- 없음.

### 테스트
- **권장**: `tests/test_reward.py`
  - 새 셀 방문 시 +REWARD_COVERAGE_NEW 가 정확히 추가되는지
  - 같은 셀 재방문 시 coverage 추가 X
  - 후진(speed<0) 시 forward speed 보상 = 0
  - `collided=True` 시 페널티
  - `reached_goal=True` 시 +REWARD_GOAL
- 테스트 케이스 받으면 작성.

### 스타일
- 기존 코드 스타일과 일치.

---

## C. Critical Path

### 데이터 정합성 / RL 학습 신호
- **🟢 가장 큰 효과 기대**: Coverage 보상이 "트랙을 따라 멀리 가는" 단조 신호를 제공. 이전 `speed*0.2` 만 있을 땐 빙빙 돌아도 보상이 같아 학습 곤란했음.
- **🟢 후진 보상 제거**: forward-only 보상으로 후진/제자리 회전 학습 안 됨.
- **🟡 코너 케이스**: 셀 크기 32px 가 너무 크거나 작으면 신호 품질 저하. 학습 결과 보고 16 / 64 로 튜닝 여지.
- **🟡 Reward Hacking 가능성**: coverage 가 한 번 다 채우면 더 이상 신호 없음. 골 못 가는 트랙에서는 1 에피소드 끝나면 보상 누적 정체. 다만 우리는 골 자체가 큰 보상이라 별 문제 안 됨.

### 성능
- step() 의 reward 계산 추가 비용 미미.

### 보안
- 없음.

---

## D. 새 라이브러리 / 학습 포인트 (JIT)
- 새 라이브러리 없음.
- 이번 변경에서 적용한 RL 개념 (공부.md 매핑):
  - **공부.md 9단계** Reward Shaping — Sparse vs Dense, Reward Hacking, Coverage bonus 의 적용 사례.
  - **공부.md 11단계** TensorBoard 로 `ep_rew_mean` 변화 보면 학습 진척도 확인 가능 — Phase 4 의 TensorBoard 와 함께 보면 됨.

---

## E. 리팩토링 / 개선
1. **`config.py` 에 보상 상수가 늘면 별도 `config_rewards.py` 로 분리 가능** — 지금은 한 파일 OK.
2. **Coverage grid 의 시각화** — Phase 5 에서 처리.
3. **Phase 3 의 출발점 분리 후, RewardCalculator 에 시작 위치도 reset 인자로 전달** 가능 (예: 출발점 기준 거리 보상). 지금은 셀 좌표만 보면 됨.

---

## F. 사용자 직접 작업 / 검토
- **이번 phase 코드는 새 학습 후에야 효과 검증 가능** → Phase 4 의 train_ai 새로 돌리고 결과 비교.
- 학습 안 되면 가중치 튜닝 후보:
  - `REWARD_COVERAGE_NEW` 5 → 10 (더 강한 진행 신호)
  - `REWARD_WALL_PENALTY` -0.5 → -1.0 (벽 회피 강화)
  - `REWARD_LIVING_COST` -0.01 → 0 (오래 살아도 페널티 안 받게)
- 결정 사항 없음 — 자동 진행.

---

## 변경 파일
- `reward.py` (신규, 56줄)
- `config.py` (보상 상수 추가)
- `racing_env.py` (RewardCalculator 사용, step 의 reward 계산 위임)
