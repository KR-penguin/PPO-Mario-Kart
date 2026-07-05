# Phase 7 — 메뉴 + 원형 트랙(5바퀴) + 폰트/이펙트/평행사변형 버튼

## 0. 전체 전략 (한 문장)
**`main.py` 의 모드 분기를 메뉴 UI 로 대체**하고, 골(터미네이션) 개념을 **라프(lap) 카운트**로 일반화하면서, 폰트/버튼/이펙트는 별도 `ui/` 모듈로 분리해 SRP 유지.

---

## 1. 작업 분할 (7개, 순서대로 진행)

### 7-A — 자동차 주변 회색 원 2개 제거 ⚙
**원인 후보 (네가 확인 필요)**:
1. **드리프트 자국**: 차 뒷바퀴 위치 두 짧은 선분(회색 (20,20,20)). 운전 중에만 발생.
2. **`_make_car_sprite` fallback**: PNG 로드 실패 시 코드 그린 헤드라이트/미등 두 원이 보임.
3. **PNG 이미지 자체 가장자리**: smoothscale 의 알파 가장자리 픽셀이 회색으로 보일 수 있음.
4. **미니맵 점**(좌상단)을 차 주변으로 오인.

대응: **세 가지 진단 path 모두 한 번에 정리** — fallback 제거 / 드리프트 색-위치 점검 / sprite scale 을 `scale` (smoothscale → scale) 로 바꿔 알파 가장자리 깨끗하게.

### 7-B — 원형 트랙 + Lap 카운터 (5바퀴) 🏁
- **새 트랙 PNG 필요** (네가 준비). 회색 도로 + 검정 벽, **출발/결승선만 초록 (0,255,0)**.
- 초록색 영역 = "골" 아니라 **lap line**. 한 번 통과 시 lap+1. 5 lap → 진짜 게임 종료.
- **Hysteresis**: 초록 영역 안에 있는 동안은 lap 증가 X (안 / 밖 transition 시에만 +1). 그렇지 않으면 한 통과에 lap 여러 번 증가.
- `Track` 에 lap line 통과 판정 추가. `RacingEnv` 에 `lap_count` 상태.
- `REWARD_GOAL` 1회당 → `REWARD_LAP` 매 lap. 5 lap 완료 시 `REWARD_FINAL` 큰 보너스.
- AI 학습 영향: obs 에 `lap_progress (0~1)` 추가 (현재 lap/5).

> 변경 파일: `track.py`, `racing_env.py`, `reward.py`, `config.py`

### 7-C — 메뉴 시스템 🎮
- **신규**: `ui/menu.py`. 게임 시작 시 메뉴 화면 → 모드 선택 → 해당 게임 모드 실행 → 끝나면 메뉴로 복귀.
- 메뉴 항목: `Manual`, `Train AI`, `Test AI`, `Competition`, `Quit`.
- **노란 배경, 빨간 제목** (사용자 지정).
- 키보드 (↑/↓/Enter) + 게임패드 (D-pad + A) + 마우스 클릭 모두 지원.
- `main.py` 의 `if MODE == ...` 분기 제거 → `run_menu_loop()` 하나만.

### 7-D — 폰트 시스템 🔤
- **신규**: `ui/fonts.py`.
- `fonts/SuperBrigadeHalftone-Jpax7.otf` → **제목용** (메뉴 타이틀, 결과 banner).
- `fonts/넥슨 카트 고딕 Medium.ttf` → **본문용** (버튼 라벨, HUD, lap counter).
- `pygame.font.Font(path, size)` 로 로드. 시스템 폰트 폴백 (파일 없으면 SysFont).
- 기존 renderer 의 `pygame.font.SysFont("Consolas", N)` 호출들도 본문 폰트로 교체.

### 7-E — 평행사변형 버튼 ▱
- **신규**: `ui/button.py`. `class ParallelogramButton`.
- 4점 polygon (좌상↗, 우상, 우하↙, 좌하). skew 각 ~15°.
- 상태: idle / hover / pressed.
- 색 스킴: idle=빨강 채우기, hover=어두운 빨강, pressed=더 어두움. 라벨은 노랑(메뉴 배경 대비).
- 클릭 콜백 지원.

### 7-F — 승리 화려한 이펙트 🎆
- **신규**: `ui/celebration.py`. `class Celebration`.
- 사용자 승리 시: confetti (수십~수백 개 색색 사각형 입자), 화면 가장자리 빛 깜빡임, 큰 글자 "YOU WIN!" 펄스 애니메이션.
- AI 승리 시: 차분한 패배 화면 (회색 톤, 정적).
- 매 프레임 update + draw. duration 후 자동 정리.
- `competition` 에서 `result` 정해진 후 호출.

### 7-G — 정리 + 통합 테스트
- 메뉴 → 게임 → 메뉴 흐름 매끄러운지
- 5 lap 학습 정상 수렴 신호 (RL 부분은 시간 필요, 일단 동작만)
- result_reports/phase7_review.md + phase7.d2

---

## 2. 핵심 추가 내용

### 새 모듈/파일
```
ui/
  __init__.py
  fonts.py        # 폰트 로더 + 캐시
  button.py       # ParallelogramButton
  menu.py         # MenuScreen + 모드 선택 루프
  celebration.py  # 승리 이펙트
```

### 새 에셋 (네가 준비)
| 경로 | 용도 |
|---|---|
| `track.png` (새 원형 트랙) | 회색 도로 + 검정 벽 + 초록 lap line | **필수** |
| `fonts/SuperBrigadeHalftone-Jpax7.otf` | 제목 폰트 | (있음) |
| `fonts/넥슨 카트 고딕 Medium.ttf` | 본문 폰트 | (있음) |

### 패턴
- **SRP**: UI = `ui/` 하위, 게임 로직 = 기존 모듈. 분리 유지.
- **State 머신** (메뉴): MENU → MANUAL/TRAIN/TEST/COMPETITION → MENU (loop)
- **Observer / Callback**: 버튼 → on_click. 메뉴가 그 콜백으로 모드 함수 dispatch.

---

## 3. 사용자 답변 받은 결정 ✅

| 항목 | 결정 |
|---|---|
| 회색 원 정체 | 스크린샷 확인 → 드리프트 자국 + PNG 알파 가장자리. **자국 제거 + 알파 깔끔 처리** |
| flashlight | **레이캐스트 노란 선 제거** (디버그 토글로 옮김) |
| 트랙 색 규약 | 지킴 (회색/검정/초록) |
| 게임 중 ESC / Xbox 메뉴 버튼 | **Pause 메뉴** (Resume / Quit to Menu) |
| Xbox controller 메뉴 조작 | **D-pad ↑/↓ 선택, A 확정, B 취소, Start/View 일시정지**. 키보드 없어도 가능 |
| 평행사변형 기울기 | **30°** |
| 메뉴 ↔ 게임 | ESC → pause → "Quit to Menu" 시 메뉴 복귀 |
| 승리 이펙트 | 화려한 이펙트 → "Press R" 안내 |

## 4. 진행 순서 확정
1. **7-A**: 회색 원 + flashlight 제거 (drift 자국 / raycast 시각화 토글)
2. **7-D**: 폰트 시스템 (`ui/fonts.py`)
3. **7-E**: 평행사변형 버튼 (30° skew)
4. **7-C**: 메뉴 시스템 — 메인 메뉴 + Pause 메뉴 + 키보드/Xbox 조작 통합
5. **7-F**: 승리 이펙트
6. **7-B**: 원형 트랙 + lap (트랙 PNG 받은 후, 따로 작업)

`input_device` 에 메뉴 조작용 메서드 추가 필요: `nav_up()`, `nav_down()`, `nav_confirm()`, `nav_cancel()`, `is_pause_pressed()`. edge-detection 으로 한 번 누름 = 한 번 발동.

---

## 4. 리스크 / 주의

1. **새 트랙 PNG 의 골 / lap line 위치** 가 바뀌면서 학습된 모델 무효화. 재학습 필요.
2. **`obs` 차원 또 변화** (12 → 13, lap_progress 추가) → VecNormalize stats 무효. 모델 재학습 필요.
3. **폰트 파일 경로 한글 포함**: `넥슨 카트 고딕 Medium.ttf` 한글 파일명 → Windows 에서 정상 로드되지만 cp949 인코딩 이슈 주의. pathlib 권장.
4. **메뉴 → 학습 모드 진입** 시 학습 동안 메뉴 차단 (학습은 long-running). 학습 중 ESC 로 빠져나오게 할까? 복잡 — **학습은 메뉴 X, terminal 출력만** 권장.
5. **승리 이펙트의 입자 수**: 너무 많으면 FPS 떨어짐. 100~200 입자 적정.

---

## 5. 변경/신규 파일 요약

| 파일 | 상태 |
|---|---|
| `ui/fonts.py` | **신규** |
| `ui/button.py` | **신규** |
| `ui/menu.py` | **신규** |
| `ui/celebration.py` | **신규** |
| `track.py` | lap line 판정 추가 |
| `racing_env.py` | lap_count, obs 추가, terminate 정책 |
| `reward.py` | REWARD_LAP / REWARD_FINAL |
| `config.py` | LAPS_TO_WIN=5, lap reward 가중치 |
| `main.py` | 모드 분기 → menu loop dispatch |
| `renderer.py` | lap counter HUD, 승리 호출, 폰트 변경 |

---

## 6. 진행 순서 (단일 묶음, 중간 멈춤 없음)
0. **너의 결정 5개 받기** (1~5 항목 위) → 그 다음
1. 7-A 회색 원 (즉시)
2. 7-D 폰트 시스템 (메뉴/이펙트 모두 의존)
3. 7-E 평행사변형 버튼 (메뉴 의존)
4. 7-C 메뉴 시스템 (main.py 까지)
5. 7-B 원형 트랙 + lap 카운터 (네가 PNG 준비된 후)
6. 7-F 승리 이펙트
7. 7-G 통합 + 리뷰

---

## 7. result_reports / done.vbs (룰 8, 11, 12)
- `result_reports/phase7_review.md` — A~F 6항목
- `result_reports/phase7.d2` — 아키텍처 + 변경 포커싱
- 작업 완료 후 `done.vbs`

---

확인해줘:
- 결정 5개 (3. 회색 원 정체, 4. 메뉴 복귀, 5. 이펙트 시간, 6. 버튼 기울기, + 새 트랙 PNG 준비 여부)
- 그 외 조정할 부분
