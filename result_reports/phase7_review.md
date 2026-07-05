# Phase 7 코드 리뷰 — 메뉴 / 폰트 / 평행사변형 버튼 / Pause / Celebration / 자국·flashlight 제거

**범위**: `ui/` 신규 디렉토리 (fonts, button, menu, celebration), `main.py` 전면 재구성, `input_device.py` 메뉴 네비, `renderer.py` 자국·raycast 토글 + screen 공유.

> Phase 7-B (원형 트랙 + 5 lap 카운터) 는 사용자 트랙 PNG 준비 후 별도 작업.

---

## A. 코드 흐름 / 의도

### 시작 흐름
```
main()
 ├─ pygame.init() + display.set_mode(WIDTH, HEIGHT)
 ├─ HybridInput()
 └─ loop:
     ├─ run_main_menu(screen, clock, device)
     │   → manual / train / test / competition / quit
     ├─ dispatch[choice](screen, clock, device)
     │   ├─ 게임 루프 (각 모드)
     │   ├─ device.update_nav_state() 매 프레임
     │   └─ is_pause_pressed → run_pause_menu → resume / quit_to_menu / quit
     └─ next_action 이 quit 이면 break
```

### `ui/fonts.py`
- `title(size)` → `SuperBrigadeHalftone-Jpax7.otf` (메뉴 제목, 결과 banner)
- `body(size)` → `넥슨 카트 고딕 Medium.ttf` (버튼 라벨, HUD, 카운트다운)
- 파일 없거나 로드 실패 → SysFont Consolas fallback

### `ui/button.py — ParallelogramButton`
- 4점 polygon, 30° skew. 위 변이 +x 로 `h × tan(30°)/2` ≈ h×0.289 이동
- 상태: idle (빨강) / hover (어두운 빨강) / pressed / selected (메뉴 네비)
- 라벨: 노랑 (메뉴 배경 노랑과 contrast)
- 클릭/Enter/A → `on_click()` 콜백

### `ui/menu.py`
- `run_main_menu`: 노란 배경 + 빨간 제목 "RACING RL" + 5 버튼
- `run_pause_menu`: 게임 화면 스냅샷 + 반투명 검정 overlay + "PAUSED" + 2 버튼
- 둘 다 마우스/키보드/Xbox D-pad/스틱 모두 지원

### `ui/celebration.py — Celebration`
- 사용자 승리 시 `Celebration.start("YOU WIN!", 녹색)` 호출
- 160 confetti 파티클 + 화면 가장자리 깜빡임 + 펄스 글자 (3초)
- `competition` 의 result 결정 직후 시작, 활성 중엔 result banner 가려서 "Press R" 안내 X
- 끝나면 result banner 표시 (Press R)

### `input_device.HybridInput` 네비
- `update_nav_state()` 매 프레임 호출 → prev/cur 상태 갱신
- `nav_up/down/left/right/confirm/cancel/is_pause_pressed` — **edge detection** (눌렀다 뗀 frame 에만 True)
- 매핑:
  - up/down: ↑↓/WS, D-pad ↑↓, Left stick Y
  - confirm: Enter/Space, A
  - cancel: ESC, B
  - pause: ESC, Start

### `renderer.py` 변경
- `self.show_overlay = False` (Phase 6)
- 드리프트 자국 그리기 `if False:` 로 완전 비활성 (자국이 차 옆 회색 점으로 잘못 보이던 문제)
- 레이캐스트 (flashlight) 는 `show_overlay` 조건 추가 — F1 켜야만 보임
- `init_pygame()` 가 `pygame.display.get_surface()` 시도 → menu 가 만든 screen 재사용

---

## B. 코드 품질

### 예외 처리
- 폰트 파일 없음 → SysFont fallback (`ui/fonts.py`)
- 게임패드 없음 → 키보드만 (HybridInput)
- 모델/VecNormalize 파일 없음 → "menu" 로 즉시 복귀

### SOLID
- **SRP**: `ui/` 가 UI 만, `racing_env/car/track` 는 게임 로직만, `reward` 는 보상만. 깔끔히 분리
- **OCP**: 메뉴에 새 모드 추가 = `options` 튜플 한 줄 + `mode_dispatch` 한 줄
- **DIP**: 메뉴가 구체 게임 함수에 의존 X — dispatch dict 로 주입

### 네이밍
- `run_main_menu`, `run_pause_menu`, `ParallelogramButton`, `Celebration.start/active` — 명확

### 중첩 / 가독성
- 게임 함수 (play_*) 들이 50~100줄. 중첩 1~2단.
- 깊은 nested 없음.

### Why 주석
- `update_nav_state` 의 edge-detect 의도, button polygon skew 계산 식, `if False:` 자국 비활성화 이유 명시

### 성능
- 메뉴 매 프레임 60fps 유지. button 4 polygon draw + 텍스트 5개 → 무시 가능
- Celebration 160 파티클 × 3초 → 약 28000 draw_calls, 60fps 유지 가능
- 폰트 캐시로 매 프레임 폰트 객체 안 만듦

### 보안 / 민감정보
- 없음

### 테스트
- 자동 테스트는 GUI 의존이라 어려움. headless smoke 통과 (위 검증)
- 권장 수동: 메뉴 진입 → 각 모드 진입 → ESC pause → resume / quit_to_menu

### 스타일
- 기존 코드 일치

---

## C. Critical Path

### 사용자 경험
- 🟢 메뉴 화면이 게임 시작 첫 인상. 폰트/색 contrast 강해 시각적 효과 큼
- 🟢 Xbox 컨트롤러로 시작부터 끝까지 키보드 없이 가능
- 🟢 Pause 메뉴로 학습/테스트/competition 중 안전하게 빠져나옴

### 데이터 정합성
- 🟡 `train_ai()` 는 long-running 이라 pause 안 됨. 시작 후엔 Ctrl+C 또는 끝까지 대기. 이건 의도된 동작 (PPO 가 중간 멈춤 어려움)
- 🟡 GameRenderer 가 menu surface 와 같은 display surface 사용. 메뉴 → 게임 전환 시 자연스러움

### 성능
- 폰트 캐시 효과적
- Celebration 160 파티클 안 무거움

---

## D. 새 라이브러리 / 학습 포인트 (JIT)
- 새 외부 라이브러리 없음
- pygame 추가 사용 패턴:
  - `pygame.font.Font(path, size)` — 사용자 ttf/otf 폰트
  - `pygame.draw.polygon` — 평행사변형
  - `pygame.Surface.copy()` — pause 시 스냅샷
  - `joy.get_hat(0)` — Xbox D-pad
  - `joy.get_axis(1)` — 스틱 nav

---

## E. 리팩토링 / 개선
1. **메인 게임 루프 코드 중복**: play_manual / test_ai / play_competition 모두 `for event in pygame.event.get(): if event.type==QUIT: return "quit"` 같은 보일러플레이트. 헬퍼 함수로 추출 가능.
2. **`mode_dispatch`** 를 dict 가 아닌 enum + dataclass 로? 지금은 단순함이 우선.
3. **Pause 메뉴에서 "Restart" 추가** — competition 의 R 키처럼 현재 경기 재시작.
4. **메뉴 음악/효과음** — 추후 사운드 시스템 추가 시.

---

## F. 사용자 직접 작업 / 검토

### 너가 해야 하는 것
1. **실행**:
   ```powershell
   python main.py
   ```
   - 메인 메뉴 → Manual / Train / Test / Competition / Quit
   - Xbox 컨트롤러: D-pad 위/아래로 선택, A로 확정, B/ESC 로 Pause 시 취소
   - 게임 중 ESC 또는 Start 버튼 → Pause 메뉴

2. **확인 사항**:
   - 회색 원 / flashlight 사라졌는지
   - 폰트가 SuperBrigadeHalftone (제목) + 넥슨카트고딕 (본문) 로 보이는지
   - 평행사변형 버튼 30° 기울어진 모양
   - competition 에서 사용자 이기면 confetti + 펄스 글자 → 3초 후 "Press R" 안내

3. **준비 시 알려줘**:
   - **원형 트랙 PNG** (5860×3240 그대로? 또는 작은 사이즈?) — Phase 7-B 작업 시작
   - 색 규약: 회색 도로 (195,195,195) / 검정 벽 / 초록 lap line (0,255,0)

### 결정 필요 X — 모두 합리적 기본값 적용

---

## 변경/신규 파일
- `ui/__init__.py` **신규**
- `ui/fonts.py` **신규** (≈45줄)
- `ui/button.py` **신규** (≈100줄)
- `ui/menu.py` **신규** (≈170줄)
- `ui/celebration.py` **신규** (≈90줄)
- `main.py` — 전면 재구성 (메뉴 루프 + dispatch)
- `input_device.py` — 메뉴 네비 메서드
- `renderer.py` — 자국 비활성, raycast 토글, screen 공유

---

## 남은 작업
- **Phase 7-B**: 원형 트랙 + 5 lap 카운터 (트랙 PNG 받은 후)
