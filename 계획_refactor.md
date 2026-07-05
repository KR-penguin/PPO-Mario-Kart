# 전체 리팩토링 계획 (Refactor v1)

## 0. 전체 전략 (한 문장)
**모든 도메인을 패키지로 분리** (config / game / rewards / rendering / modes / ui / tests) 하고, 게임 코드/렌더링 코드의 **거대 함수와 인라인 로직을 Strategy/Component 패턴으로 쪼개** 변경에 강한 구조로.

---

## 1. 현재 상태 한눈에

| 파일 | LOC | 문제 |
|---|---|---|
| `renderer.py` | **404** | HUD/미니맵/sprite/effects/popup/celebration 모두 한 클래스. SRP 심각 위반 |
| `main.py` | **327** | manual/train/test/competition 4함수 + boilerplate 중복 (event/pause/rumble) |
| `racing_env.py` | 232 | `step()` 80줄 (충돌, lap, reward 다 인라인) |
| `track.py` | 182 | 픽셀 조회 + BFS + walkable cells 한 클래스 |
| `input_device.py` | 205 | nav 매핑 인라인 (dict 분리 가능) |
| `reward.py` | 121 | 모든 보상 항목 단일 `compute()` 안 |
| `config.py` | 83 | 도메인 무관 상수 한 파일 |
| `ui/menu.py` | 195 | main/pause 메뉴 중복 패턴 |

테스트 코드 0건. git 저장소 아님.

---

## 2. 목표 구조

```
.
├── main.py                   # 진입점만 (얇게)
├── config/                   # 도메인별 상수
│   ├── physics.py / reward.py / game.py / ui.py / training.py / colors.py
├── game/                     # 게임 도메인 (gym Env + 물리)
│   ├── env.py / car.py / track.py / pathfinder.py
│   ├── collision.py          # substep sliding 분리
│   └── observation.py        # _get_obs 분리
├── rewards/                  # 보상 (Strategy 확장)
│   ├── calculator.py         # 항목 모음
│   └── terms.py              # ForwardSpeed/Coverage/Wall/Lap/PathDistance 등
├── rendering/                # 렌더링 컴포넌트
│   ├── renderer.py           # 조율자 (renderer 의 얇은 핵심)
│   ├── components/
│   │   ├── hud.py / minimap.py / sprite_cache.py / popup.py
│   │   ├── countdown.py / result_banner.py / sensor.py
│   ├── effects.py            # SkidMarks (기존 effects.py)
│   └── celebration.py        # ui/celebration.py 이동
├── modes/                    # 게임 모드 함수들
│   ├── manual.py / train.py / test_mode.py / competition.py
│   └── game_loop.py          # 공통 boilerplate (event/pause/render)
├── input/                    # input_device 분리
│   ├── keyboard.py / gamepad.py / hybrid.py / nav_mapping.py
├── ui/                       # 메뉴 (소폭 정리)
│   ├── fonts.py / button.py / menu.py / menu_loop.py (공통화)
├── assets/                   # 에셋 이동
│   ├── tracks/track.png
│   ├── cars/*.png
│   └── fonts/...
└── tests/                    # 단위 테스트
    ├── test_reward_terms.py / test_collision.py / test_pathfinder.py
    └── test_track_colors.py
```

---

## 3. 단계 분할 (refactor/v1 브랜치 안에서 sub-commit)

### Step 0 — Git 초기화 + main 보존
- `git init` + `.gitignore` (체크포인트/tb_logs/.pyc/__pycache__ 등 제외)
- 현재 상태를 `git add -A && git commit -m "snapshot: pre-refactor state"` 으로 main 에 commit
- `git checkout -b refactor/v1` 분기

### Step 1 — config/ 분리 ⚙ (영향 광범위, 가장 먼저)
- `config.py` → `config/{colors, physics, reward, game, ui, training}.py`
- 기존 `from config import X` 를 `from config.physics import X` 등으로 일괄 변경
- `config/__init__.py` 에서 backward-compat re-export (점진 마이그레이션)

### Step 2 — rewards/ 분리 + RewardTerm Strategy
- `reward.py` → `rewards/calculator.py` + `rewards/terms.py`
- 각 항목 (ForwardSpeed / Backward / Coverage / Wall / LapBonus / FinalBonus / PathDistance) 별 클래스
- `RewardCalculator` 가 term 리스트 보유, 매 step 누적

### Step 3 — game/ 분리 + Env step() 슬림화
- `racing_env.py` → `game/env.py` + `game/collision.py` (substep sliding) + `game/observation.py`
- `track.py` → `game/track.py` (픽셀 조회) + `game/pathfinder.py` (BFS distance map, walkable cells)
- `effects.py` → `rendering/effects.py`
- `env.step()` 가 collision/lap/observation 헬퍼 호출만

### Step 4 — rendering/ 컴포넌트 분리
- `renderer.py` 의 `_draw_*` 메서드들을 `rendering/components/{hud, minimap, popup, sprite_cache, countdown, result_banner, sensor}.py` 로
- `rendering/renderer.py` 가 컴포넌트 순서대로 draw 호출만

### Step 5 — modes/ 분리 + GameLoop 공통화
- `main.py` 의 4 모드를 `modes/{manual, train, test_mode, competition}.py`
- `modes/game_loop.py` 에 공통 boilerplate (event pump, pause check, rumble cooldown)
- `main.py` 는 `pygame.init` + 메뉴 → 모드 dispatch 만 (~50줄 목표)

### Step 6 — input/ + ui/ 정리
- `input_device.py` → `input/{keyboard, gamepad, hybrid, nav_mapping}.py`
- `ui/menu.py` 의 main/pause 공통 로직을 `ui/menu_loop.py` 로

### Step 7 — assets/ 이동
- `track.png` → `assets/tracks/track.png`
- `images/cars/` → `assets/cars/`
- `fonts/` → `assets/fonts/`
- 로더 경로 일괄 수정

### Step 8 — tests/ 추가
- `tests/test_reward_terms.py`: 각 RewardTerm 단위 검증
- `tests/test_collision.py`: substep sliding 시나리오 (정면/사이드/맵 밖)
- `tests/test_pathfinder.py`: BFS 결과 검증 (작은 mock track)
- `tests/test_track_colors.py`: 도로/벽/골 분류

### Step 9 — 통합 검증 + 머지
- `python main.py` (manual/competition/test 각 모드) 동작 검증
- headless smoke test (`pytest tests/`)
- 리뷰 + 다이어그램 작성
- `git checkout main && git merge --no-ff refactor/v1`

---

## 4. 의도적으로 **하지 않을** 것

- **학습된 모델 재학습** — 리팩토링은 동작 보존. ppo_racing_model.zip 그대로 사용 가능해야 함
- **PPO 하이퍼파라미터 / 보상 수치 변경** — 가중치는 그대로, 구조만
- **트랙 PNG / 자동차 PNG 변경** — 에셋 그대로 (위치만 이동)
- **UI 색/폰트 변경** — 동작 보존
- **새 기능 추가** — 리팩토링은 행동 동등성. 새 기능은 별도 phase

---

## 5. SOLID / 패턴

| 원칙 | 적용 |
|---|---|
| **SRP** | renderer 의 200+ 줄 클래스를 7개 컴포넌트로. modes 함수가 boilerplate 안 가짐 |
| **OCP** | RewardTerm Strategy — 새 보상 항목 추가 시 1 파일만 |
| **DIP** | `Env` 가 구체 `RewardCalculator` 대신 인터페이스에 의존. `Renderer` 가 컴포넌트 list 받음 |
| **Composition over inheritance** | Renderer 가 컴포넌트 인스턴스 list 보유 (상속 X) |
| **Strategy** | RewardTerm, InputDevice (기존), Renderer Component |

---

## 6. 결정 / 확인 필요

1. **assets/ 이동에 따른 git 경로 변경** — `track.png`, `images/cars/`, `fonts/` 다 옮기면 .gitignore 도 영향. 동의?
2. **`config/__init__.py` 에서 backward-compat re-export** 일정 기간 유지 후 제거할지, 즉시 모든 import 갈아엎을지. 즉시 갈아엎는 게 깔끔하지만 검증 부담. **기본: 즉시 일괄 변경.**
3. **테스트 프레임워크** — pytest 사용 (`pip install pytest` 필요). 동의?
4. **Step 0 의 pre-refactor snapshot commit** — 학습 결과물 (checkpoints/, tb_logs/, *.zip, *.pkl) 도 같이 add 할지, `.gitignore` 로 제외할지. **기본: 제외** (학습 산출물은 git 추적 부적합, 크기 큼).

---

## 7. 산출물 (룰 8, 11, 12)

- `result_reports/refactor_review.md` — A~F 6항목 (전체 리팩토링 단위로 하나)
- `result_reports/refactor.d2` — Before/After 아키텍처
- 작업 완료 후 `done.vbs`
- 각 Step 마다 git commit (영어, 실무 스타일):
  - `refactor: split config into domain modules`
  - `refactor: extract reward terms into Strategy pattern`
  - `refactor: separate collision/observation from env`
  - `refactor: decompose renderer into components`
  - `refactor: extract mode functions and game loop`
  - `refactor: split input device modules`
  - `refactor: relocate assets to assets/ directory`
  - `test: add unit tests for reward/collision/track`

---

## 8. 진행 순서 (브랜치 안)
0. `git init` + `main` 보존 + `refactor/v1` 분기
1. config → 2. rewards → 3. game → 4. rendering → 5. modes → 6. input/ui → 7. assets → 8. tests → 9. 통합 검증 → main 머지

중간에 동작 깨지면 즉시 그 step revert 후 재검토 (각 step 끝에 `python main.py` 빠른 smoke).

---

승인 부탁:
- 위 4가지 결정 (assets 이동, backward-compat, pytest, snapshot commit 범위)
- 위 디렉토리 구조 OK 인지
- 시작 명령
