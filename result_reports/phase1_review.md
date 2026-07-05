# Phase 1 코드 리뷰 — 벽 충돌 물리화

**범위**: `car.py` (`crash()` 변경), `racing_env.py` (`step()` 변경)
**목적**: 벽/맵 경계 충돌 시 에피소드를 종료시키지 않고 "물리적 차단"으로만 처리하여, RL 에이전트가 가장자리 거동을 학습할 수 있게 한다.

---

## A. 코드의 흐름, 내용, 의도

### `car.py — Car.crash()`
- **Before**: `self.speed = -self.speed * 0.5` (벽에 부딪히면 반대 방향으로 튕김, 범퍼카 효과)
- **After**: `self.speed = 0.0` (단순 정지)
- **의도**: 잔디 깊이 박힌 상태에서 `-speed*0.5` 로 튕기면 다음 프레임에 또 부딪혀 진동이 발생, 학습 신호에 잡음을 만들었음. 충돌 시 "그냥 멈춤"으로 명확화.

### `racing_env.py — RacingEnv.step()`
1. `self.car.update()` 로 일단 이동
2. **(NEW)** 맵 밖이면 → `crash()` 호출 + 좌표 clamp + `prev_x/prev_y` 동기화
   - 기존 `reward = -100; terminated = True` 제거
3. 잔디면 → `crash()` (이전과 동일)
4. 골이면 → `+500`, `terminated = True`
5. **(FIX)** `obs = self._get_obs()` 호출을 충돌 처리 **이후로** 이동
   - 기존 코드는 충돌 처리 전 obs를 반환하던 버그가 있었음
6. `truncated = frames > MAX_FRAMES`

### 종료 조건의 변화
| 상황 | Before | After |
|---|---|---|
| 잔디 충돌 | crash, 계속 진행 | crash, 계속 진행 (동일) |
| 맵 밖 이탈 | -100 + terminated | crash, 계속 진행 |
| 골 도달 | +500 + terminated | +500 + terminated (동일) |
| 1500 프레임 초과 | truncated | truncated (동일) |

---

## B. 코드 품질 점검

### 예외 처리
- **출발점이 맵 밖인 경우의 안전망 추가**: `crash()` 후에도 좌표가 맵 밖일 가능성(예: `prev_x/prev_y` 자체가 맵 밖) 대비해 `clamp(0, width-1)` 강제 후 `prev_x/prev_y` 동기화. ✅
- 단, **출발점이 잔디(off-track)에 있는 경우는 미해결** — Phase 3 출발점 보정에서 처리 예정.

### SOLID
- **SRP**: `Car` 는 자기 물리만(`update`, `crash`), `RacingEnv` 가 world-interaction(맵 경계, 잔디 판정, 종료) 책임. 책임 분리 유지됨. ✅
- **OCP**: 보상 함수가 여전히 `step()` 안에 인라인 — Phase 2에서 `RewardCalculator` 로 분리 예정.
- **DIP**: 변경 없음.

### 중복 코드
- 없음. clamp 로직이 한 군데(맵 밖 분기) 안에만 있음.

### 네이밍
- 기존 명명 유지 (`crash`, `is_out_of_map`, `is_off_track`, `is_goal`). 의미 명확.

### 중첩
- `if/elif` 3단 — 깊이 1단, 가독성 양호.

### Why 주석
- `crash()` 의 `speed=0.0` 결정에 대한 이유 주석 추가 ✅
- `racing_env.py` 의 "off-map 도 종료 안 시키는 이유" 주석 추가 ✅

### 성능
- `step()` 안에 `get_color_at()` 호출 횟수 변화 없음 (1~2회). 성능 영향 없음.

### 보안 / 민감정보
- 해당 사항 없음.

### 테스트
- 현재 테스트 코드 없음. **Phase 1 테스트 케이스를 네가 작성해서 전달해주면 그에 맞춰 테스트 코드 작성** (prompt.md Rule 9).
- 권장 케이스(아이디어):
  1. 차가 맵 밖 좌표로 이동했을 때 `terminated == False` 이고 좌표가 맵 안으로 복귀하는지
  2. 차가 잔디 좌표로 이동했을 때 `terminated == False` 이고 `prev` 좌표로 복귀하는지
  3. 차가 골 좌표로 이동했을 때 `terminated == True` 이고 reward >= 500 인지
  4. 1500 프레임 초과 시 `truncated == True` 인지

### 스타일가이드
- 별도 `Coding_Convention.md` 없음. 기존 코드 스타일(snake_case, docstring 한국어) 유지.

---

## C. Critical Path

### 데이터 정합성 (RL 학습 신호)
- **🟢 가장 큰 영향**: off-map 종료를 제거함으로써 가장자리에서의 학습 신호가 -100 단발이 아닌 "지속적인 0 보상 + 정지" 로 바뀜.
  - 이전: 가장자리 한 번 닿으면 에피소드 끝 → 가장자리 학습 불가
  - 이후: 가장자리에서도 계속 시도 가능 → 정상적인 RL 학습 가능
- **🟡 잠재 이슈**: 현재 보상이 `speed * 0.2` 라 후진(음의 speed)도 음의 보상을 받음 → 에이전트가 후진으로 가장자리에 박혀있는 게 차라리 손해가 적음. Phase 2 에서 `max(0, speed)` 로 바꿔야 함.

### 성능
- `step()` 의 처리량 변화 미미.

### 보안
- 해당 사항 없음.

---

## D. 새 라이브러리 / 학습이 필요한 부분 (Just-in-Time)

Phase 1 에서는 **새 라이브러리 도입 없음**.

다만 이번 변경의 RL 이론적 배경 — 다음 항목을 `공부.md` 의 해당 단계와 연결해서 참고:
- **`terminated` vs `truncated`** 의 차이 (공부.md 7단계): 이 둘이 PPO 의 GAE 계산에서 다르게 처리됨. `terminated=True` 면 다음 상태의 value를 0으로 두지만, `truncated=True` 면 다음 상태의 value를 bootstrap 함. 그래서 "맵 밖이라고 terminated 시키면" 사실은 "이후 상태가 없다"라고 critic 에게 잘못 가르치는 셈.
- **Sparse vs Dense Reward** (공부.md 9단계): 이번 변경으로 가장자리에서의 reward가 sparse 해짐(-100 한 방 → 0 연속). Phase 2 에서 dense 신호(coverage)를 추가해 보완할 예정.

---

## E. 리팩토링 / 개선 포인트

1. **`step()` 안의 보상 계산 인라인** — Phase 2 에서 `RewardCalculator` 클래스로 분리 (Strategy 패턴).
2. **`crash()` 호출 후의 좌표 보정 로직** — 지금은 env 안에서 직접 좌표를 만지는데(`self.car.x = ...`), 이게 약간 캡슐화를 깸. `Car.force_clamp(width, height)` 같은 메서드로 옮길 수 있음. **Phase 3 출발점 보정 작업에서 같이 처리** 예정.
3. **`renderer.init_pygame()` 이 `RacingEnv.__init__()` 에서 무조건 호출됨** — 학습 시 불필요한 윈도우 생성. **Phase 3 에서 lazy init** 으로 변경 예정.
4. **출발점 `(640, 360)` 이 트랙 PNG 크기(1152×648) 기준 잘못된 좌표** — 트랙 보고 도로 위 좌표로 변경 필요. **Phase 3** 에서 처리.

---

## F. 사용자 직접 작업 / 검토 필요

### 너가 직접 해야 하는 것
1. **이 Phase 1 변경의 동작 확인** — 수동 모드 실행:
   ```bash
   cd "C:/Users/User/Desktop/학교/강화학습 레이싱 게임"
   python main.py  # MODE="manual" 로 설정되어 있음
   ```
   - 차를 일부러 맵 밖으로 몰아봐서 **에피소드가 reset 되지 않고** 차가 경계에 멈추는지 확인
   - 잔디로 박아봐서 차가 그 자리에 멈추는지 확인 (튕기지 않음)
   - 골에 진입하면 reset 되는지 확인

2. **테스트 케이스 작성** (prompt.md Rule 9) — 위 B항목의 권장 케이스 참고해 너가 정식 테스트 케이스 문서를 만들어 주면 그에 맞춰 `test_phase1.py` 작성.

3. **Git 저장소 초기화 여부 결정** — 현재 디렉토리가 git repo 가 아님. Phase 별 커밋을 시작하려면 `git init` 필요. 진행 원하면 알려줘 (브랜치명: `feature/wall-collision-physical` 추천).

### 검토해줘야 하는 것
- **계획.md 의 종료 조건 정책 (C 항목)** — 골/시간초과/stuck → 종료, 충돌 → 종료 X. 이대로 OK인지.
- **다음 Phase 진행 승인** — Phase 2(보상 함수 재설계) 시작해도 되는지.

---

## 마무리
- Phase 1 작업 완료
- 다음: 너의 동작 확인 + 승인 후 Phase 2 진행

---

# Phase 1 Hotfix — 사용자 보고 이슈 반영

사용자 동작 확인 중 보고된 2건 + 코드 점검 중 발견한 1건을 같은 Phase 1 범위에서 처리.

## 보고/발견 이슈

| # | 증상 | 원인 | 영향 |
|---|---|---|---|
| H1 | 차가 벽에 박히면 가끔 못 빠져나옴 | (a) `crash()` 후 `speed=0` 이면 `car.update()` 의 `abs(speed)>0.1` 게이트 때문에 angle 변경 안 됨. (b) 대각선 접촉도 두 축 모두 롤백되어 사실상 정지. | 학습 시 stuck 에피소드 다수 → 학습 효율 저하 |
| H2 | 테스트 모드에서 `PermissionError: 'ppo_racing_model'` | `ppo_racing_model.zip` 파일과 `ppo_racing_model/` **디렉토리** 가 동시에 존재. `PPO.load("ppo_racing_model")` 가 suffix 없는 경로로 먼저 시도해 디렉토리를 열려다 실패. | 테스트 모드 자체가 안 돌아감 |
| H3 (발견) | 🚨 골 색상 미스매치 | 실제 골 픽셀 색은 `(34, 177, 76)` 이지만 `COLOR_GOAL = (0, 255, 0)` 정확 일치(`==`) 비교. 차가 골 위에 가도 `is_goal=False`, `is_off_track=True` → 진입 자체 불가. | **학습이 안 됐던 가장 큰 원인 중 하나** (골 자체가 도달 불가 영역) |

## 조치

### H1 — Stuck 해결
- **`car.py:update()`**: `abs(speed) > 0.1` 분기에서 `else: self.angle += steering * 2.0` 추가 → 정지 상태에서도 약한 회전 허용 (벽 탈출용)
- **`racing_env.py:step()`**: 충돌을 X축/Y축 분리해서 체크하는 **sliding collision** 로 변경
  - X-only 이동 시도 → 막히면 X 롤백 / Y-only 이동 시도 → 막히면 Y 롤백
  - 양축 모두 막힘 → `speed = 0`
  - 한 축만 막힘 → `speed *= 0.5` (벽 따라 미끄러지면서 감속)
  - 결과: 정면 충돌만 정지시키고, 대각선/스치는 충돌은 자연스럽게 벽 따라 이동

### H2 — PPO.load 경로
- **`main.py`**: `MODEL_NAME / MODEL_FILE` 상수로 분리, `PPO.load(MODEL_FILE)` (즉 `"ppo_racing_model.zip"`) 으로 명시
- 같은 이름의 디렉토리가 잔존하면서 `.zip` 이 없는 케이스는 별도 경고 메시지

### H3 — 골 색상 매칭 (사용자 협의)
- **사용자가 track.png 의 골 픽셀을 정확히 `(0, 255, 0)` 으로 새로 칠해주기로 합의**
- 코드 측은:
  - `config.py`: `COLOR_GOAL = (0, 255, 0)`, `COLOR_TOLERANCE = 0` (정확 일치)
  - `track.py`: `_color_close(color, target)` 헬퍼 추가 (현재 tolerance=0 이라 `==` 와 동일하지만, Phase 2에서 체크포인트/마커 색 추가될 때 재사용 가능)
  - `is_off_track()` 도 이 헬퍼로 골 색을 명시적으로 walkable 처리 (기존엔 정확 매칭 실패하면 off-track으로 빠지던 구조 → 명시화)

## 사용자 직접 작업 (F 항목 갱신)
1. **track.png 골 픽셀을 (0, 255, 0) 정확히 채워서 저장** ← 너 작업
2. **잔존 `ppo_racing_model/` 디렉토리 삭제 권장** (안 지워도 코드가 `.zip` 명시하므로 동작은 함. 깔끔하게 하려면):
   ```powershell
   Remove-Item -Recurse -Force ppo_racing_model
   ```
   ⚠️ 이건 옛날 학습 모델 풀어둔 흔적이라 지워도 무방하지만, 직접 확인 후 실행해줘.
3. **재테스트**: 현재 `.zip` 로 학습된 모델이 있으면 `MODE="test"` 로 다시 시도. 골 색 수정 전이라면 일단 차가 골 위로 못 들어가는 건 그대로니, 일단 **manual 모드로 벽 stuck 만 먼저 확인** 하는 게 좋음.

## 변경 파일 (Hotfix 포함 최종)
- `car.py` — `crash()`, `update()` 변경
- `racing_env.py` — `step()` 충돌 처리 sliding 으로 재작성
- `config.py` — `COLOR_GOAL` 명시, `COLOR_TOLERANCE` 추가
- `track.py` — `_color_close` 헬퍼, `is_off_track`/`is_goal` 정리
- `main.py` — `MODEL_FILE` 상수, 테스트 경로/안내

---

# Phase 1 Hotfix v2 — 빠른 속도 stuck 추가 수정

## 보고 이슈
- **벽에 *빠르게* 박으면 차가 계속 낌** (느린 속도에서는 OK, 골/매뉴얼 OK 확인됨)

## 원인 분석
이전 hotfix 의 sliding 은 새 위치(nx, ny) 와 prev(px, py) 한 쌍만 비교했음.
- `speed=10` 처럼 빠른 경우 한 프레임 dx≈10px → (nx, py) 도 (px, ny) 도 잔디 깊숙이 박힘 → 양축 막힘 → `(px, py)` 로 복귀 + `speed=0`
- 사용자가 UP 누르고 있으면 다음 프레임에 다시 0.5px 박혀서 또 막힘 → 위치가 변하지 않음 ("낀 느낌")

## 조치

### V2-1: Substep Sliding (1픽셀 단위)
- `racing_env.py` 에 `_slide_axis_x`, `_slide_axis_y` 헬퍼 추가
- `prev → new` 사이를 **1픽셀 단위로 쪼개** 매 단계마다 `is_off_track` 체크
- 벽에 닿기 직전(마지막 안전 픽셀)에서 멈춤
- 효과: 빠른 속도여도 벽 직전까지는 항상 진행

### V2-2: 정면 충돌 시 Backoff (1.5px)
- 양축 모두 막힘(`fully_blocked`) 시 진행방향 반대로 1.5px push
- backoff 위치가 안전(off-track 아니고 맵 안)할 때만 적용
- 효과: 매 프레임 같은 자리에서 박히는 진동을 끊어, 차가 살짝씩 뒤로 빠지면서 angle 회전으로 탈출 경로 찾을 수 있음

## SOLID 점검
- `_slide_axis_x/y` 를 `Env` 의 private helper 로 둔 이유: 충돌 처리는 "world에 대한 차의 상호작용" 이라 `Car` 보다는 `Env` 책임. `Car` 는 자기 물리만.
- 두 헬퍼는 거의 동일 패턴이라 DRY 위반처럼 보이지만, axis별로 `is_off_track(x, fixed_y)` vs `is_off_track(fixed_x, y)` 가 달라서 일반화하면 가독성이 더 떨어짐. 의도적으로 평행 구조 유지.

## Critical Path (성능)
- 1픽셀 substep → 한 프레임 최대 ~20번 `is_off_track` 호출 (speed=10일 때).
- `is_off_track` = pygame surface 픽셀 1회 조회. 60fps × 20회 = 1200/sec. 무시할 수준.
- 학습 시 vec env 4개 병렬이면 4800/sec → 여전히 OK.

## 사용자 직접 작업
- `python main.py` (MODE=manual) → 벽에 **풀 가속(UP 계속 누름) 으로** 박아서 끼지 않는지 확인
- 살짝 뒤로 빠지면서 LEFT/RIGHT 회전으로 빠져나가지는 동작 확인

---

# Phase 1 Hotfix v3 — backoff 제거 + StuckDetector (실무 표준)

## 보고 이슈 (v2 회귀 + 추가)
1. **가만히 있는데 차가 뒤로 가는 현상** — v2 의 backoff 가 가만 있을 때도 매 프레임 발동하는 버그
2. **저절로 뒤로 가서 박으면 껴버림** — 1번 → 후진 → 벽 → backoff 안전체크에 막혀 못 빠짐
3. **끼면 좀 있다가 reset** — `MAX_FRAMES=1500` (25초) truncate 만 있어 stuck 시간 낭비
4. **train 에선 goal 나오는데 test 시 벽 박음** — 학습 신호 약함 + `deterministic=True` 가 좁은 길 못 통과

## 실무 표준 솔루션
| 카테고리 | 표준 기법 | 우리 적용 |
|---|---|---|
| 충돌 처리 (게임 물리) | Sliding (normal projection) + CCD/substep | ✅ substep slide (X/Y axis-aligned 근사) |
| 정지 객체 | 자동 이동 금지 (Box2D/Unity 등) | ✅ **backoff 제거** |
| 학습 효율 | Stuck/timeout detection, frame skip | ✅ StuckDetector (60프레임 spread 검사) |
| RL 평가 | Stochastic + Deterministic 둘 다 보기 | ✅ `USE_DETERMINISTIC` 토글 |
| Sample efficiency | 짧은 에피소드, 빠른 reset | ✅ MAX_FRAMES 1500 → 900 |

## 조치

### V3-1: backoff 제거
- `racing_env.py:step()` 의 `if fully_blocked: ... backoff push` 블록 삭제
- 정면 충돌 시엔 `speed = 0` 만 (실무 게임 물리 정석)
- 부작용 해결: 가만 있을 때 후진 X, 뒤로 가서 박힘 X

### V3-2: StuckDetector
- `racing_env.py` 에 `StuckDetector` 클래스 신규 (deque-based, SRP)
- 최근 `STUCK_WINDOW=60` 프레임 동안 (xmax−xmin)+(ymax−ymin) < `STUCK_MIN_SPREAD=5.0` 이면 stuck → `truncated=True`
- info dict 에 `"stuck": True` 표시 (Phase 4 에서 학습 로그에 카운트 가능)

### V3-3: 정지 회전 강화
- `car.py:update()` 의 else 분기: `steering * 2.0` → `* 3.0`
- 60fps × 3°/frame = 180°/초 → backoff 없어도 핸들로 충분히 빠르게 탈출

### V3-4: MAX_FRAMES 단축
- `config.py`: 1500 → 900 (15초). 짧은 에피소드 다수가 표본 효율 ↑.

### V3-5: deterministic 토글
- `main.py:test_ai()`: `USE_DETERMINISTIC = False` 기본값
- 학습 부족 시 deterministic 의 mean action 이 좁은 통로 실패 → stochastic 으로 정책 분포 확인

## SOLID
- **SRP**: stuck 판정을 `StuckDetector` 로 분리. Env 는 위치 update 만 넘기고 판정 결과만 받음.
- **OCP**: stuck 판정 알고리즘 교체(예: 이동 거리 누적합, 각도 회전 추가) 시 Env 코드 수정 없이 가능.

## Critical Path
- **학습 효율** ↑: stuck 에피소드를 1500→60 프레임으로 cutoff. 동일 timestep 안 실 학습 에피소드 수가 늘어남.
- **수동 플레이 일관성**: 가만 있는 차가 안 움직이는 정상 동작 회복.

## 변경 파일 (v3 누적)
- `config.py` — MAX_FRAMES, STUCK_WINDOW, STUCK_MIN_SPREAD
- `car.py` — 정지 시 회전 강도 3.0
- `racing_env.py` — backoff 제거, StuckDetector 통합
- `main.py` — `USE_DETERMINISTIC = False`

## 사용자 직접 작업
- manual: 가만 있으면 정지, UP+박기 시 회전으로 탈출 가능
- train + test 새로 돌려서 4번 이슈 (test 벽 박음) 가 Phase 2 보상 재설계 이후 개선되는지 비교

