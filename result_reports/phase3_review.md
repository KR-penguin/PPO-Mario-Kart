# Phase 3 코드 리뷰 — 출발점 분리 + Lazy Renderer

**범위**: `config.py` (START_X/Y/ANGLE), `car.py` (reset 사용), `racing_env.py` (renderer init 제거), `track.py` (display 없이 load fallback)
**목적**: (a) 출발점을 의도된 도로 좌표로 명시화, (b) 학습 모드에서 pygame 윈도우를 띄우지 않게 해 속도/리소스 절약.

---

## A. 코드 흐름 / 의도

### Start point
- `config.py`: `START_X=180.0, START_Y=200.0, START_ANGLE=0.0` 추가 (도로 위, 골에서 멀리)
- `car.py:reset()`: 하드코딩 `WIDTH//2, HEIGHT//2, 90` → config 값 사용

### Lazy renderer
- `racing_env.RacingEnv.__init__()`: `self.renderer.init_pygame()` 호출 **제거**
- `renderer.GameRenderer.render()`: 이미 `init_pygame()` 을 lazy 로 호출하므로 흐름 그대로
- `track.Track.load()`: `pygame.image.load` 후 `.convert()` 가 display 필요 → `try/except pygame.error` 로 fallback. 학습(headless) 시엔 convert 없이 surface 그대로, manual/test 시엔 display 만들어진 후라 convert 정상 동작.

### Smoke test (headless)
```
$ python -c "from racing_env import RacingEnv; ...
obs shape: (9,)
after 5 steps: reward=0.216, term=False, trunc=False
car position: 187.0, 200.0, speed: 2.26
visited cells: 1
headless OK"
```
→ pygame display 없이 env 동작 확인.

---

## B. 코드 품질

### 예외 처리
- `track.load()` 의 `try: img.convert() except pygame.error: pass` — `pygame.error` 만 specifically 잡아서 다른 예외(파일 없음 등)는 그대로 throw.
- pygame.init() 중복 호출 가능성 → `if not pygame.get_init():` 가드 추가.

### SOLID
- **SRP**: 출발점 정보를 config 로 모음. Car 는 출발점을 "알 필요 없이" 받기만 함.
- **OCP**: 출발점 변경 시 config 한 줄 수정. 코드 변경 없음.
- **DIP**: track 이 display 가 있든 없든 동일 인터페이스 제공.

### 네이밍
- `START_X`, `START_Y`, `START_ANGLE` — 명확.

### 중첩 / 가독성
- 변경 부위 모두 단순 직선 코드. 새 중첩 없음.

### Why 주석
- `racing_env` 의 lazy init 이유, `track.load` 의 convert fallback 이유 모두 주석화.

### 성능
- 학습 모드에서 **pygame display 생성 비용 절감** (몇 ms ~ 수십 ms / 환경 인스턴스).
- vec env 로 n_envs 늘릴 때 큰 차이 — 4개 띄우면 windows 4개 안 뜸.
- convert 안 한 surface 의 `get_at()` 성능: convert 한 것보다 약간 느리지만, 픽셀 1회 조회 단위라 무시 가능.

### 테스트
- **권장**: `tests/test_env_headless.py`
  - `RacingEnv()` 생성 + `reset()` + `step()` 이 pygame display 없이 성공
  - `env.car.x == START_X, env.car.y == START_Y` 검증
- 테스트 케이스 받으면 작성.

### 스타일
- 기존 동일.

---

## C. Critical Path

### 데이터 정합성
- 🟢 출발점이 도로 위 확정 (PIL 로 미리 픽셀 색 검증함: `(180,200) → (0,0,0)` road).
- 🟡 만약 추후 트랙 PNG 가 바뀌면 출발점도 재검증 필요. README/계획.md 에 이 의존성 명시.

### 성능
- 학습 시 윈도우 미생성. n_envs=4 로 늘릴 때 효과 큼.

### 보안
- 없음.

---

## D. 새 라이브러리 / 학습 포인트 (JIT)
- 새 라이브러리 없음. pygame 의 lazy/headless 사용법만 적용.
- 학습 포인트:
  - pygame.display 없이 image.load + get_at() 가능
  - `.convert()` 의 의미: 픽셀 포맷을 display 와 동일하게 맞춰 blit 성능 ↑. headless 에선 필요 없음.

---

## E. 리팩토링 / 개선
1. **`Car` 가 config 모듈에 직접 의존** — DI 로 받게 할 수도 있지만 (생성자에 spawn 좌표 인자), 지금은 단순함이 우선. 추후 멀티 spawn (Domain Randomization) 도입 시 분리.
2. **`Track.load()` 의 fallback** — 학습 시 surface 가 unconverted 이면 manual/test 로 모드 전환 시 첫 render 가 살짝 느릴 수 있음 (display 만들어진 후 reconvert 안 함). 현재 시나리오는 모드 전환 안 하므로 무시 가능.

---

## F. 사용자 직접 작업 / 검토
- 출발점을 (180, 200) 으로 두는 게 적절한지 학습 시 결과 보고 조정 가능. 다른 좋은 후보: (300, 300), (200, 500) 등 (모두 도로 위 확인됨).
- `START_ANGLE=0` (오른쪽 보고 시작) — 트랙 따라 가다 골(우상단) 만남. 학습 잘 되면 그대로, 안 되면 다른 각도 시도.
- 결정 필요 없음 — 자동 진행.

---

## 변경 파일
- `config.py` — START_X/Y/ANGLE 추가
- `car.py` — reset 이 config 값 사용
- `racing_env.py` — renderer init 제거 (Lazy)
- `track.py` — pygame.init guard + convert fallback
