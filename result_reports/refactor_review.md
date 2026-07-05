# Refactor v1 — 코드 리뷰

**범위**: 전체 코드베이스 재구조화. 단일 파일 → 도메인별 패키지.
**브랜치**: `refactor/v1` (9 sub-commits) → `main` 머지 예정.
**행동 보존 검증**: 30-step forward = 101.03 / backward = 19.55 (pre-refactor 와 정확 일치).
**테스트**: pytest 27 케이스 모두 통과.

---

## A. 코드 흐름 / 의도

### Before (단일 파일)
```
main.py          327  (4 모드 함수 + dispatch)
renderer.py      404  (HUD/미니맵/sprite/popup/celebration/banners 한 클래스)
racing_env.py    232  (step() 80줄, 충돌/lap/obs 인라인)
track.py         182  (픽셀 조회 + BFS + walkable cells)
input_device.py  205  (keyboard/gamepad/hybrid/nav 한 파일)
reward.py        121  (모든 보상 항목 단일 compute)
config.py         83  (도메인 무관 상수)
car.py            84
effects.py        73
ui/menu.py       195
ui/button.py     108
ui/fonts.py       42
ui/celebration.py 134
TOTAL          ~2190 LOC
```

### After (패키지 구조)
```
main.py                 28   <- 진입점만
config/                ~85   colors/game/physics/reward/training/ui
game/                 ~330   env/car/track/pathfinder/collision/observation
rewards/              ~150   calculator + terms (7 Strategy 클래스)
rendering/            ~480   renderer + sprite + effects + celebration + 5 components
modes/                ~310   manual/train/test_mode/competition + game_loop
controls/             ~210   keyboard/gamepad/nav_mapping/hybrid
ui/                   ~345   button/menu/fonts (이미 분리돼 있음)
tests/                ~305   27 단위 테스트
TOTAL                ~2645 LOC (테스트 포함, +20%)
```

### 흐름
```
main.py
 └─ run_main_menu(device) → 모드 선택
     └─ modes/DISPATCH[choice](screen, clock, device)
         ├─ modes/manual.py:    RacingEnv + game_loop.handle_frame_chrome
         ├─ modes/competition.py: 2× RacingEnv + Countdown + Celebration
         ├─ modes/train.py:     SubprocVecEnv + PPO.learn (long-running)
         └─ modes/test_mode.py: PPO.load + DummyVecEnv + render loop

각 모드 안 RacingEnv.step():
 ├─ car.update(steer, accel)          # game/car.py
 ├─ collision.resolve(car, track)     # game/collision.py
 ├─ lap counter hysteresis            # env 내 직접 (소량)
 ├─ reward_calc.compute(...)          # rewards/calculator.py
 │   └─ 7 RewardTerm.compute(ctx)     # rewards/terms.py
 └─ observation.build(car, track)     # game/observation.py
```

---

## B. 코드 품질

### 예외 처리
- 파일 누락 fallback 유지: 폰트(SysFont), PNG sprite(코드 그린), VecNormalize stats(정규화 X)
- 컨트롤러 미연결: KeyboardInput 으로 자동 fallback
- BFS 도달 불가 셀: `inf` 거리 + path_distance 가 큰 fallback 값 반환

### SOLID
- **SRP**: 모든 파일이 단일 책임. 평균 70 LOC. 최대 195 (`ui/menu.py`, 두 함수만)
- **OCP**: 새 RewardTerm 추가 = 1 클래스 + `RewardCalculator._terms` 에 append. 새 메뉴 모드 = `DISPATCH` 한 줄.
- **DIP**: `RacingEnv` 가 `RewardCalculator` 인터페이스에만 의존. `RewardCalculator` 가 `RewardTerm` 인터페이스에만. `Pathfinder` 는 `Track` 인터페이스에만.
- **Composition**: `RewardCalculator` 가 7 term 합성. `GameRenderer` 가 7 component (Minimap/LapCounter/...) 합성. 상속 X.

### 중복 / 보일러플레이트
- `main.py` 의 4 모드 공통 코드 → `modes/game_loop.py:handle_frame_chrome()` 단일 함수로 통합 (~40 LOC 절약)
- 키 매핑 한 곳: `controls/nav_mapping.py` 의 `read_keyboard()` / `read_gamepad()`. 키 변경 시 한 군데만.

### 네이밍
- 패키지/모듈 명사형 (game, rewards, rendering, modes, controls).
- 함수 동사형 (build, resolve, compute, render, draw).
- private prefix `_` 일관.

### 중첩 / 가독성
- 최대 중첩 2단 (예: collision.resolve 의 substep loop).
- 거대 함수 사라짐 — env.step ~50줄 (이전 80), renderer.render ~60줄 (이전 100+).

### Why 주석
- 각 모듈 상단에 "Why 분리" 명시.
- 비자명 결정 (BFS 셀 크기, REVERSE 비대칭 제거 이유, fully_blocked 의 intended_to_move 전제 등) 주석화.

### 성능
- 행동 보존 검증 완료 (값 정확 일치).
- 환경 객체 생성 시간 ~700ms (BFS 거리맵 한 번). 학습 동안은 같음.
- 컴포넌트 분리로 함수 호출 1회 추가됐지만 micro-overhead 무시 가능.

### 보안
- 없음.

### 테스트
- **27 unit tests** (pre-refactor: 0).
- 커버:
  - `rewards/terms.py`: ForwardSpeedReward 의 +/- speed, WallPenalty toggle, LivingCost 상수, CoverageReward 재방문 X, LapBonus 의 fast 보너스 곡선, FinishBonus, _fast_bonus 선형 보간.
  - `game/collision.py`: free move / idle (rumble bug 회귀 테스트) / partial X-block / sliding / clamp.
  - `game/track.py`: road/grass/goal/oom 분류, goal_center.
- pytest 1.4s.

### 스타일
- snake_case + 한국어 docstring (기존 일관).

---

## C. Critical Path

### 행동 보존 (가장 중요)
- 30-step forward 누적 reward = 101.03 (pre-refactor 와 동일)
- 30-step backward = 19.55 (동일)
- obs shape (12,) (변경 X)
- 학습된 `ppo_racing_model.zip` 그대로 호환됨 (재학습 불필요)

### 데이터 정합성
- `_slide_axis` 인자 순서 버그 발견 + 수정 (Step 3 commit). pre-refactor 의 정확한 동작과 일치.

### 성능
- 학습 throughput 변화 없음 (객체 생성은 1회).

### 보안
- 없음.

---

## D. 새 라이브러리 / 학습 포인트 (JIT)
- **pytest 9.0.3** 신규. `pip install pytest`.
  - `tests/conftest.py` 의 `SDL_VIDEODRIVER=dummy` 로 headless pygame
  - `pytest.approx` 로 부동소수 비교
  - tmp_path fixture 로 mini track PNG 합성

---

## E. 리팩토링 / 개선 잔여

1. **ui/menu.py 195 LOC** — `run_main_menu` / `run_pause_menu` 공통화 가능. 작은 추상화 손실 vs SRP 이득 미미. 일단 유지.
2. **config/__init__.py re-export** — backward compat. 모든 사용처가 `config.physics` 등 명시적 경로로 갈아탔는지 grep 으로 확인 후 제거 가능.
3. **logging** — 현재 `print(...)` 다수. `logging` 모듈로 일관화하면 학습/디버그 분리 가능.
4. **type hints** — 매개변수에 부분적. mypy 통과까지는 추가 작업.
5. **테스트 커버리지** — Env/Renderer 통합 테스트 (현재 단위만). Env step 의 lap 카운트 시나리오, competition 의 결과 판정 등.

---

## F. 사용자 직접 작업 / 검토

### 너가 해야 하는 것
1. **실행 검증** — 각 모드 정상 작동 확인:
   ```powershell
   python main.py
   ```
   - 메뉴 → Manual / Train / Test / Competition / Quit
   - lap counter / 미니맵 / 카운트다운 / 결과 banner / celebration 모두 정상
   - 컨트롤러 / 키보드 둘 다 동작

2. **테스트 실행**:
   ```powershell
   pytest tests/
   # 27 passed in ~1.4s
   ```

3. **머지 결정** — 현재 `refactor/v1` 에 9 commit. `main` 으로 fast-forward 또는 `--no-ff` 머지 둘 다 가능. 권장: **`--no-ff` 머지** (history 에 refactor 묶음 보존).
   ```powershell
   git checkout main
   git merge --no-ff refactor/v1 -m "Merge refactor/v1: structural cleanup + tests"
   ```

4. **(선택) backward-compat re-export 제거** — `config/__init__.py` 의 `from config.X import *` 들. 모든 호출이 `config.physics` 등 명시 경로 쓰면 안전.

### 결정/검토 필요
- 통합 검증 후 머지 OK 인지

---

## 변경 파일 요약 (refactor/v1 9 commits)

| Commit | 변경 |
|---|---|
| snapshot | pre-refactor state on main |
| 1: config | config.py → config/{physics,reward,game,colors,ui}.py |
| 2: rewards | reward.py → rewards/{calculator,terms}.py (Strategy) |
| 3: game | racing_env+car+track → game/{env,car,track,pathfinder,collision,observation}.py |
| 4: rendering | renderer.py + effects.py + ui/celebration.py → rendering/* + components/* |
| 5: modes | main.py 의 4 모드 → modes/{manual,train,test_mode,competition,game_loop}.py |
| 6: controls | input_device.py → controls/{keyboard,gamepad,nav_mapping,hybrid}.py |
| 7: assets | track.png + images/cars + fonts → assets/{tracks,cars,fonts} |
| 8: tests | tests/{test_reward_terms,test_collision,test_track_colors}.py (27 cases) |

---

## 머지 후 다음 작업 가이드 (선택)
- 새 보상 항목 추가 → `rewards/terms.py` 에 클래스 1개 + `calculator.py:_terms` 추가
- 새 UI 모드 → `modes/<name>.py` + `modes/__init__.py:DISPATCH` 추가 + `ui/menu.py:options` 추가
- 새 차 색상 → `rendering/sprite.py:COLOR_TO_CAR_IMAGE` 매핑 추가
- 새 입력 장치 → `controls/<device>.py` + `HybridInput.__init__` 통합
- 새 트랙 → `assets/tracks/<name>.png` + `RacingEnv(track_path=...)` 인자
