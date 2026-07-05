# Phase 6 — Controller + Debug-Off + Drift Effect

## 0. 전체 전략 (한 문장)
입력/효과/디버그를 **모두 Strategy/플래그 패턴으로 분리**해서, 차/Env/학습 코드를 건드리지 않고 추가/교체할 수 있게 만든다.

---

## 1. 작업 3건 분할 (한 묶음으로 진행, 단계는 안에서 순차)

### Phase 6-A — 기본 디버그 끄기 ✂ 가장 작음
- `renderer.GameRenderer.__init__`: `show_overlay=True` → **`False`**
- 사용자가 F1 누르면 켜짐 (기존 토글 동작 유지)
- 끝.

### Phase 6-B — Xbox 4세대 컨트롤러 호환 🎮
**설계 (Strategy 패턴)**
```
input_device.py (신규)
 ├─ InputDevice (Protocol)        # get_action() -> np.ndarray[2]
 ├─ KeyboardInput                 # 기존 방향키
 ├─ GamepadInput                  # pygame.joystick
 └─ HybridInput                   # gamepad 있으면 gamepad, 아니면 keyboard
```
**Xbox 매핑 (pygame.joystick, SDL2 표준)**
| 입력 | 게임 액션 |
|---|---|
| Left stick X (axis 0) | steering (action[0]) |
| Right trigger (axis 5, 0..1) | accel forward (action[1]+) |
| Left trigger (axis 4, 0..1) | brake/reverse (action[1]−) |
| B button | reset (competition R 키 대체) |

**데드존**: `|axis| < 0.15 → 0` 으로 클램프

**main.py 변경 최소화**:
- `play_manual` / `play_competition` 가 `device = HybridInput()` 생성 후 `device.get_action()` / `device.get_button("reset")` 만 호출. pygame 키 코드 인지 X.

### Phase 6-C — 드리프트 이펙트 (타이어 자국) 🛞
**판정 기준 (단순 + 게임적 자연스러움)**
- `|steering| > 0.6 AND |speed| / MAX_SPEED > 0.5` → 드리프트 중
- 충돌(sliding 진행 + speed*=0.5) 발생 시에도 1프레임 드리프트로 취급

**구현 (Effects 모듈)**
```
effects.py (신규)
 └─ SkidMarks
    - deque maxlen=2000 (선입선출, 메모리 상한)
    - add(car): 차의 뒷바퀴 좌우 위치 2개 (트랙 좌표) 추가
    - draw(surface, cam_x, cam_y): 카메라 오프셋 적용 후 진한 회색 점/선
    - clear() (필요 시)
```

**렌더링 위치**: 트랙 blit 직후 → 사용자/AI 차 그리기 전 (= 차 뒤에 자국)

**Renderer 통합**:
- `GameRenderer.skid_marks = SkidMarks()` 멤버 추가
- `render()` 내부에서 `car` 및 `opponents` 각각의 드리프트 상태 판정 후 `add()`
- 점은 트랙 좌표 누적 → 학습 시(render 안 부름) 자국 안 쌓임 ✓

**자국 모양**
- 길이 ~6px 의 짧은 선분 (차 진행방향 따라)
- 색: `(40, 40, 40)` 진한 회색, alpha 200

---

## 2. 핵심 추가 내용 (새 라이브러리/패턴)
- **`pygame.joystick`** — 외부 패키지 X. pygame 내장
- **Strategy 패턴** — `InputDevice` 인터페이스로 입력 추상화
- **데드존 처리** — 컨트롤러 표준 기법

> SOLID
> - **SRP**: 입력 = `InputDevice`, 시각 효과 = `SkidMarks`, 게임 로직 = `RacingEnv`. 깔끔히 분리
> - **OCP**: `InputDevice` 새 구현(예: 핸들/터치) 추가 시 main.py 의 단일 라인 변경

---

## 3. 너가 결정/검토해줘야 하는 부분
1. **Xbox 컨트롤러 버튼 매핑** — 위 표대로 OK 인지. 다른 매핑 원하면 알려줘.
   - 특히 `LY 축으로 가속/감속` 도 가능. 트리거 방식 vs 스틱 방식 둘 중 선택. **기본: 트리거 방식** (더 직관적)
2. **드리프트 판정 임계값** — `steering>0.6 + speed>50%` 가 너무 빡빡하면 자국 잘 안 남음. 0.4 / 30% 로 완화 가능. 실제 플레이 보고 조정.

---

## 4. 변경/신규 파일 요약
| 파일 | 변경 |
|---|---|
| `input_device.py` | **신규** — KeyboardInput, GamepadInput, HybridInput |
| `effects.py` | **신규** — SkidMarks |
| `config.py` | gamepad 데드존, 드리프트 thresholds 상수 추가 |
| `renderer.py` | `show_overlay=False`, `SkidMarks` 통합 |
| `main.py` | play_manual / play_competition 가 `InputDevice` 사용 |

---

## 5. 산출물 (룰 8, 12)
- `result_reports/phase6_review.md` — A~F 6항목
- `result_reports/phase6.d2` — 전체 + 변경 포커싱 다이어그램
- 작업 완료 후 `done.vbs` (룰 11)

---

## 6. 학습(공부.md) 영향
이번 작업은 RL 본체와 무관 → `공부.md` 갱신 없음.
(pygame.joystick 사용법은 게임 개발 일반 지식)

---

## 7. 리스크 / 주의
1. **컨트롤러 미연결 환경에서 GamepadInput 생성 시 IndexError** → HybridInput 안에서 try/except 로 fallback
2. **드리프트 자국이 트랙 surface 에 직접 그려지지 않고 별도 surface 에 누적** → 카메라 이동 시 자국이 트랙과 정확히 같이 움직이게 좌표 누적은 트랙 절대좌표 기준
3. **competition 모드의 두 차 모두 드리프트** → 한 `SkidMarks` 인스턴스에 둘 다 add 하면 됨. 색 구분 불필요(둘 다 검회색)

---

진행 순서: 6-A (1줄) → 6-B (input_device.py + main.py 적용) → 6-C (effects.py + renderer.py 통합).
중간 멈춤 없이 한 묶음으로 끝까지.
