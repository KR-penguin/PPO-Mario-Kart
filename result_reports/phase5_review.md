# Phase 5 코드 리뷰 — 시각화 디버그 (Coverage overlay + HUD)

**범위**: `renderer.py` 확장, `racing_env.py` 의 `render()` 가 overlay dict 전달
**목적**: 학습/디버그 시 (a) coverage 가 실제로 어디까지 채워졌는지 (b) 현재 reward 누적/속도/위치 가 한눈에 보이도록.

---

## A. 코드 흐름 / 의도

### `GameRenderer.render(car, track, sensors=None, overlay=None)`
- `overlay` 가 None 이면 기존 동작 (트랙 + 센서 + 차)
- overlay 가 있으면:
  1. **Coverage**: `visited_cells` 의 각 `(cx, cy)` 셀을 카메라 오프셋 적용 후 화면 안에만 반투명 녹색(60,200,80,70) 으로 그림
  2. **HUD**: frame / total_reward / cells / speed / angle / pos / 도움말. 검정 반투명 박스 위에 흰 글자.
- `F1` 키 누르면 `show_overlay` 플래그 토글 → coverage + HUD 모두 끄거나 켬.

### `GameRenderer._draw_hud()`
- 폰트는 `pygame.font.SysFont("Consolas", 14)`.
- HUD 라인을 list 로 모아서 위에서 아래로 stack.

### `RacingEnv.render()`
```
sensors = self.car.get_sensor_data(self.track)
overlay = {
  "visited_cells": self.reward_calc.visited_cells,
  "cell_size": COVERAGE_CELL_SIZE,
  "frames": self.frames,
  "total_reward": self._total_reward,
}
self.renderer.render(self.car, self.track, sensors, overlay=overlay)
```

### `_total_reward` 누적
- `__init__` / `reset` 에서 0.0
- `step` 에서 매번 `+= reward`
- HUD 표시용 (학습 자체엔 영향 없음)

---

## B. 코드 품질

### 예외 처리
- overlay 의 키가 없으면 그 줄만 skip (`if "frames" in overlay`).
- off-screen culling: 카메라 밖 셀은 draw 안 함 → 큰 트랙도 성능 OK.

### SOLID
- **SRP**: 시각화 디버그 = Renderer 만의 책임. RewardCalculator/Env 는 보상 계산 자체에 집중.
- **OCP**: overlay dict 가 인터페이스. 새 시각화 항목 (예: 충돌 표시) 은 overlay 에 키 추가 + renderer 에서 분기 추가만 하면 됨.
- **DIP**: Renderer 가 RewardCalculator 클래스를 직접 알 필요 없음 — overlay dict 만 봄.

### 네이밍
- `visited_cells`, `cell_size`, `total_reward` — 직관적.
- `_draw_hud` private prefix.

### 중첩 / 가독성
- `_draw_hud` 분리해서 `render()` 본체 짧게 유지.
- coverage 그리기 루프 안에 culling 조건만 1단 중첩.

### Why 주석
- Renderer 클래스 docstring 에 Phase 5 추가 내용 명시.
- F1 토글 의도 명시.

### 성능
- coverage 매 프레임 그리기: 화면 안 셀 수 × 1 rect draw. 화면 안 셀 최대 ~ (1280/32) × (720/32) ≈ 900 개. 픽셀 SRCALPHA blit 1회 + per-cell draw → 무시 가능 (60fps 유지).
- HUD: 7~8 라인 × 1 text render 매 프레임. font.render 캐시 안 함 (소량이라 OK).

### 보안
- 없음.

### 테스트
- pygame 의존 시각화 코드라 자동화 테스트 어려움. 수동 시각 확인이 표준.
- 권장: 스크린샷 비교 테스트 (`pygame.image.save` + golden image). Phase 우선순위 낮음.

### 스타일
- 기존 코드 스타일과 일치.

---

## C. Critical Path

### 디버깅 가치 (가장 큰 효과)
- 🟢 **Coverage 가 어디까지 채워졌는지 한눈에** → 보상 함수가 의도대로 진행 신호를 주는지 확인 가능.
- 🟢 **누적 reward 가 양수/음수로 어떻게 흐르는지** → reward shaping 튜닝 시 즉시 피드백.
- 🟢 **속도/각도/위치** → stuck 의심 시 즉시 진단.

### 성능
- 학습 시엔 render() 호출 X → 시각화 코드 안 돔. 학습 throughput 영향 0.

### 보안
- 없음.

---

## D. 새 라이브러리 / 학습 포인트 (JIT)
- 새 라이브러리 없음.
- pygame 추가 사용 패턴:
  - `pygame.Surface((W, H), pygame.SRCALPHA)` — 알파 채널 있는 surface
  - `pygame.font.SysFont(name, size)` — 시스템 폰트
  - 이벤트 큐에서 `KEYDOWN` 잡기

---

## E. 리팩토링 / 개선
1. **HUD 폰트 캐시** — 매 프레임 `font.render` 호출이 부담되면 텍스트별 캐시 가능. 지금은 7~8 라인이라 미세 영향.
2. **Coverage Surface 캐시** — 매 프레임 다시 그리는데, visited_cells 가 늘 때만 redraw 하도록 dirty flag 가능. 우선순위 낮음.
3. **F2: HUD 만 / F1: coverage 만** 으로 토글 분리도 가능. 단순함 위해 한 플래그로 묶음.
4. **렌더링 시 골 위치 강조** — 화면 안에 골이 들어왔을 때 반짝이게. 추가 작업.

---

## F. 사용자 직접 작업 / 검토
1. **manual 모드 실행** 해서 시각화 확인:
   ```powershell
   python main.py
   ```
   - HUD 좌상단에 frame/reward/cells/speed/angle/pos
   - 운전한 영역에 녹색 셀이 채워지는지
   - `F1` 으로 끄고 켜기

2. **test 모드** (학습 후) 에서도 같은 overlay 가 보임 — 정책이 어떤 영역까지 도달하는지 시각적으로 확인 가능.

3. 결정 필요 없음. 자동 진행.

---

## 변경 파일
- `renderer.py` (Coverage overlay + HUD + F1 토글)
- `racing_env.py` (`render()` 가 overlay dict 전달, `_total_reward` 누적)
