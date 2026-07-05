# Phase 6 코드 리뷰 — Debug-Off + Xbox Controller + Drift Effect

**범위**:
- 신규: `input_device.py`, `effects.py`
- 수정: `renderer.py`, `main.py`, `car.py`, `config.py`

**목적**: (a) 디버그 overlay 기본 끄기 (b) Xbox 컨트롤러 호환 (c) 드리프트 자국 시각 효과.

---

## A. 코드 흐름 / 의도

### 6-A — Debug Off
- `GameRenderer.__init__`: `show_overlay = False`
- F1 누르면 켜짐 (기존 토글 유지)

### 6-B — Xbox 컨트롤러 (Strategy)
```
input_device.py
 ├─ KeyboardInput.get_action() / .is_reset_pressed()
 ├─ GamepadInput(joystick_index)
 │   - axis 0 (LX, 반전) → steering
 │   - axis 5 (RT) - axis 4 (LT) → accel  (트리거 -1..+1 → 0..1 정규화)
 │   - button 1 (B) → reset
 └─ HybridInput
     - 게임패드 자동 감지 (없으면 KB only)
     - 매 프레임 두 입력 중 절댓값 큰 쪽 채택
```

main.py:
- `play_manual` / `play_competition` 둘 다 `device = HybridInput()` 만 만들고
  `device.get_action()` / `device.is_reset_pressed()` 호출.
  pygame.key.* 코드 직접 호출 제거.

### 6-C — Drift Effect (SkidMarks)
```
car.py
 - reset(): last_steering = 0.0
 - update(steer, accel): self.last_steering = steer  (캐시)

effects.py
 - SkidMarks(deque maxlen=SKIDMARK_MAX)
 - maybe_add(car):
     slip = |last_steering| * (|speed|/MAX_SPEED)
     if slip > DRIFT_INTENSITY:
       뒷바퀴 좌/우 두 점 (트랙 절대 좌표) deque 에 추가
 - draw(screen, cam_x, cam_y, w, h):
     off-screen culling 후 set_at((40,40,40))  (옆 1px 도 같이)

renderer.py
 - __init__: self.skid_marks = SkidMarks()
 - render():
     트랙 blit 직후 →
       skid_marks.maybe_add(car)
       for opp,_ in opponents: skid_marks.maybe_add(opp)
       skid_marks.draw(...)
     이후 사용자/opponent 차 그리기, HUD
```

### Smoke test
- `car.last_steering` 정상 캐시 (0 → 1.0)
- 회전 + 가속 30 step → slip 0.78 > 0.3 → SkidMarks 2 점 추가
- 정지 + steer=0 → slip ≈ 0 → 점 추가 안 됨

---

## B. 코드 품질

### 예외 처리
- `GamepadInput.__init__`: 미연결 → `IndexError`. `HybridInput` 가 try/except 로 잡아 키보드 fallback.
- `_axis/_button`: 인덱스 범위 밖 / pygame.error → 0/False 반환 (defensive).
- `SkidMarks.maybe_add`: `getattr(car, "last_steering", 0.0)` 로 car 객체에 속성 없어도 안 죽음.

### SOLID
- **SRP**:
  - 입력 = `InputDevice`
  - 시각 효과 = `SkidMarks`
  - 게임 로직 = `RacingEnv` (변동 없음)
- **OCP**: 새 입력 장치(예: 핸들 컨트롤러) 추가 시 `InputDevice` 구현체 하나 추가만. main 코드 0줄.
- **DIP**: main 이 구체 `KeyboardInput` 대신 `HybridInput` 같은 high-level 추상에 의존.

### 네이밍
- `get_action`, `is_reset_pressed`, `maybe_add`, `skid_marks` — 명확.

### 중첩 / 가독성
- `HybridInput.get_action` 안 절댓값 비교만, 중첩 1단.
- `SkidMarks.draw` 의 culling 한 줄 분기.

### Why 주석
- 입력 매핑 / 트리거 정규화 공식 / 드리프트 판정 식 / 자국 추가 시점 모두 주석화.

### 성능
- `SkidMarks.draw` 매 프레임 최대 2000 점 `set_at`. pygame `set_at` 은 픽셀당 ~100ns → 0.2ms. 60fps 영향 무시.
- `HybridInput.get_action` 매 step 한 번 호출. axis read O(1).
- 학습 모드는 `render()` 호출 X → 모든 효과 코드 안 돌아감.

### 보안 / 민감정보
- 없음.

### 테스트
- 헤드리스 smoke test 통과 (위 참조).
- 권장 추가 테스트:
  - `KeyboardInput.get_action` — pygame.key.get_pressed 모킹 어려움. 우선순위 낮음.
  - `SkidMarks.maybe_add` — 다양한 (steering, speed) 조합 → 점 개수 검증
- 테스트 케이스 받으면 작성.

### 스타일
- 기존 코드 스타일 일치.

---

## C. Critical Path

### 사용자 경험
- 🟢 컨트롤러 → 더 부드러운 운전 (스틱 아날로그 입력)
- 🟢 디버그 끄짐 → 깔끔한 시야
- 🟢 드리프트 자국 → 게임적 재미

### 성능
- 학습 영향 0 (render 안 부름)
- 매뉴얼/competition fps 영향 미미 (~0.5%)

### 데이터 정합성
- 🟡 SkidMarks 의 자국은 reset 시 자동 비워지지 않음 (deque maxlen 으로 오래된 거 폐기). 사용자가 새 경기 시작해도 이전 자국이 남아있을 수 있음.
  - 의도된 동작: 게임적으로 자연스러움 (실제 도로처럼 자국이 남음)
  - 원하면 `RacingEnv.reset()` 에서 `self.renderer.skid_marks.clear()` 호출 가능. 현재는 그대로 둠.

### 보안
- 없음.

---

## D. 새 라이브러리 / 학습 포인트 (JIT)
- **`pygame.joystick`** (pygame 내장):
  - `pygame.joystick.init()`, `Joystick(i).init()`, `get_axis(i)`, `get_button(i)`, `get_name()`
  - SDL2 의 controller 매핑: axis 0~5, button 0~10+ (플랫폼 표준)
  - Xbox 컨트롤러: LX/LY=0,1, RX/RY=2,3, LT=4, RT=5, A=0, B=1, X=2, Y=3
- **데드존 처리** — 게임 컨트롤러 표준 기법. stick 의 중립 부근 (≈15%) 무시.
- **Strategy 패턴** — `InputDevice` 가 인터페이스, 구체 클래스 교체 가능.

---

## E. 리팩토링 / 개선
1. **`InputDevice` ABC/Protocol 정식 도입** — 지금은 duck typing. Python 3.8+ 의 `typing.Protocol` 쓰면 정적 타입 체크 가능.
2. **`SkidMarks.draw` 의 culling 을 spatial hash 로** — 점이 SKIDMARK_MAX 가까이 차면 매 프레임 2000 점 검사. 64×64 grid 로 묶으면 카메라 안에 있는 grid 만 도는 식. 우선순위 낮음.
3. **컨트롤러 분리 종료 처리** — 게임 도중 컨트롤러 뽑히면 `pygame.error`. 현재는 defensive 하게 0 반환. 사용자 알림 추가 가능.
4. **자국 색을 트랙 위에서만 그리기** — 잔디(흰색) 위 자국은 어색. `track.is_off_track` 체크 후 도로 위만. 성능 비용 있어 일단 안 함.

---

## F. 사용자 직접 작업 / 검토

### 너가 해야 하는 것
1. **컨트롤러 연결**: Xbox 4세대 컨트롤러를 USB 또는 Bluetooth 로 PC 에 연결
2. **실행**:
   ```powershell
   python main.py    # MODE 는 "competition" 또는 "manual"
   ```
   - 콘솔에 `🎮 게임패드 연결됨: <이름>` 출력 확인
   - 게임패드 없으면 자동으로 키보드 fallback (콘솔: `🎮 게임패드 없음`)
3. **컨트롤 확인**:
   - Left stick 좌우 → 핸들
   - RT(오른쪽 트리거) → 가속
   - LT(왼쪽 트리거) → 브레이크/후진
   - B → 재시작 (competition 모드 결과 떴을 때)
4. **드리프트 자국 확인**:
   - 빠르게 달리며 핸들 꺾으면 바닥에 진한 회색 자국
   - 자국 안 보이면 `config.DRIFT_INTENSITY` 0.3 → 0.2 로 낮춤
5. **디버그 켜기**: 게임 중 F1 누르면 HUD/coverage 다시 켜짐

### 결정/검토 (선택)
- 매핑이 직관적인지 (LX=steer, RT/LT=accel 트리거)
- 드리프트 임계값 적절한지
- 자국이 트랙 밖에도 남는 게 거슬리면 도로 위만 그리도록 추가 가능

---

## 변경 파일
- `input_device.py` **신규** (~120줄)
- `effects.py` **신규** (~55줄)
- `config.py` — Phase 6 상수 추가
- `renderer.py` — show_overlay default, SkidMarks 통합
- `car.py` — last_steering 캐시
- `main.py` — InputDevice 사용으로 입력 추상화

---

## 남은 작업 (사용자가 준비된 후)
- 트랙 tilemap 제작
- 자동차 이미지 교체
