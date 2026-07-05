# Phase 8-E 코드 리뷰 — 맵 에디터

**신규/변경 파일**:
- `modes/map_editor.py` (신규, ~260 LOC) — 캔버스 + 도구 패널 + 저장/불러오기
- `modes/__init__.py` — DISPATCH 등록
- `ui/menu.py` — "맵 에디터" 항목
- `tests/test_map_editor.py` (신규, 9 케이스)

**테스트**: 78 passed (기존 69 + 신규 9)

---

## A. 코드 흐름 / 의도

### 화면 레이아웃
```
┌───────────────────────────┬─────────┐
│                           │ 도구    │
│                           │  ⊙ 도로  │
│   캔버스 (1040×720)        │  ⊙ 잔디  │
│                           │  ⊙ CP    │
│   pygame.draw.circle /    │  ⊙ 골    │
│   pygame.draw.line 으로    │  ⊙ 지움  │
│   현재 도구 색으로 페인트  │         │
│                           │ 브러시 N │
│                           │ 출발각 ° │
│ 출발화살표 (좌하)          │ 안내    │
└───────────────────────────┴─────────┘
```

### 도구 (5개)
| key      | 라벨        | 색 (`config.colors`)       |
|----------|------------|---------------------------|
| road     | 도로       | COLOR_ROAD = (195,195,195) |
| grass    | 벽/잔디    | COLOR_GRASS = (130,200,130) |
| cp       | 체크포인트 | COLOR_CHECKPOINT = (127,127,127) |
| goal     | 결승선     | COLOR_GOAL = (0,255,0)      |
| eraser   | 지우개     | COLOR_GRASS                  |

### 조작
- 마우스 좌클릭 드래그: 현재 색 페인트 (line + circle 조합으로 빈틈 없게)
- 마우스 우클릭: 잔디색 지움
- 마우스 휠: 브러시 크기 ±2 (clamp 2..120)
- Q/E: start_angle ±5°
- S: 저장 (이름 입력 화면 = `run_nickname_input`)
- L: 가장 최근 PNG 불러오기 (mtime 기준)
- C: 캔버스 클리어
- ESC: 메뉴 복귀

### 저장 흐름
```
S 누름
  └─ run_nickname_input(default=map_001/002/...)
       └─ 이름 받음 (또는 자동 default)
            └─ _detect_cp_order(canvas)  # BFS cluster + 중심 좌표
                 └─ MapData(name, start_angle, checkpoint_order)
                      └─ map_loader.save_map → PNG + JSON
```

CP 검출 알고리즘은 `Track._detect_checkpoints` 와 동일 (BFS connected components + 30 픽셀 threshold).

---

## B. 코드 품질

### SOLID
- **SRP**: editor 가 UI + 로직, save 는 `map_loader.save_map` (이미 정의됨) 위임.
- **DRY**: `_detect_cp_order` 가 `Track._detect_checkpoints` 와 유사 — 향후 공통화 가능 (현재는 surface 입력 vs 인스턴스 method).

### 예외 처리
- 불러오기 실패: `pygame.error` catch → status_msg 표시 + 동작 계속.
- 저장 이름 입력 취소: default 이름 사용 (사용자가 ESC 했어도 자동 default 로 진행 — 데이터 손실 방지).

### 네이밍
- TOOLS list of tuples — `(key, label, color)`.
- `_detect_cp_order` — return 형식 (list of (x, y) float).
- `_panel_button_at(mx, my) → int | None` — Optional 반환 명시.

### 중복
- _detect_cp_order ↔ Track._detect_checkpoints: 향후 `game/track_analysis.py` 같이 분리 가능. 현재 ROI 낮음.

### 가독성
- 큰 함수 (`run_map_editor`) 약 130 LOC — 이벤트 처리가 길어 분기 많음. `if/elif` 깊이 2단 유지.
- 그리기 로직은 `_draw_panel` 로 분리.

### 테스트 (신규 9)
- `_next_default_name`: 첫 번호 / skip / gap
- `_detect_cp_order`: empty / single / 다중 cluster / 작은 노이즈 무시
- dispatch 등록 확인
- TOOLS 색 규약 일치 검증

---

## C. Critical Path

### 데이터 무결성
- 저장 시 PNG + JSON 동시 생성 (atomicity 없음 — PNG 만 저장 후 JSON 실패 시 mismatch 가능). MVP 단계라 일단 best-effort.
- `_detect_cp_order` 의 30 픽셀 threshold — 사용자가 작게 그린 CP 는 무시될 수 있음. 브러시 크기 ≥10 px 권장.

### 사용자 경험
- 마우스 드래그 빈틈 방지: `circle` + 마지막 점 ↔ 현재 점 사이 `line` 으로 보장.
- 캔버스 사이즈 1040×720 (CANVAS_W = WIDTH - PANEL_W). RacingEnv 가 WIDTH/HEIGHT 1280×720 기준. 에디터 캔버스가 게임 화면보다 약간 작음 — 트랙이 작은 형태가 됨.
- 사용자가 큰 트랙 그리고 싶으면 외부 도구 (Photoshop/GIMP) 사용 후 PNG drop 가능.

### 호환성
- 저장한 맵: 8-D 의 MapData 포맷 100% 호환 → solo/competition/test 에서 즉시 사용.
- 사용자 캔버스 색이 트랙 색 규약과 정확히 일치 (TOOLS 가 config.colors 참조).

### 성능
- 60 FPS 유지. 캔버스 1040×720 surface blit 매 frame OK.
- CP 검출 (BFS) 은 저장 시 1회만 — 큰 cluster 도 ms 단위.

### 보안
- 외부 파일 로드 (L 키) — pygame.error catch. 잘못된 PNG 도 안전.
- 사용자 이름 입력: `run_nickname_input` 가 최대 12자 + 영숫자/한글만 → 경로 traversal 위험 X.

---

## D. 새 라이브러리 / 학습 포인트

- 신규 라이브러리 X. pygame 표준 (draw, surfarray, image.save).
- 학습 포인트: **drawing 빈틈 방지** — 마우스 motion 이 60 FPS 면 픽셀 단위로 끊겨 보임. circle + 직전점 line 조합이 표준 trick.

---

## E. 리팩토링 / 개선 잔여

1. **CP 순서 GUI 매기기**: 현재는 픽셀 스캔 순서 자동. 향후 "CP 번호 매기기" 모드 (각 cluster 클릭 → 순서 부여) 추가 검토.
2. **불러오기 선택 화면**: 현재 가장 최근 1개만. 8-D 의 map_select 와 비슷한 그리드 picker 통합 가능.
3. **Undo/Redo**: 캔버스 surface 스냅샷 list (deque maxlen=20) 로 간단 구현 가능. 사용자 편의 향상 큼.
4. **확대/축소 + 스크롤**: 작은 캔버스라 일단 1:1. 큰 맵 그리려면 향후 필요.
5. **CP 검출 코드 중복**: `Track._detect_checkpoints` 와 `_detect_cp_order` 통합 (surface or instance method).

---

## F. 사용자 직접 작업 / 검토

1. **실제 사용 검증**:
   ```powershell
   python main.py
   ```
   - 메뉴 → 맵 에디터 → 도로 칠하기 → CP 3개 → 골 (초록) → S 로 저장
   - 메뉴 → 맵 선택 → 방금 저장한 맵 선택 → 솔로 → 주행

2. **CP 순서 검증**: 에디터에서 그린 CP 가 픽셀 스캔 순서 = 사용자 의도 순서가 아닐 수 있음. 저장 후 JSON 파일 열어 `checkpoint_order` 확인. 다르면 수동 편집.

3. **테스트**: `pytest tests/` → 78 passed.

다음 단계: 8-G (6인전 competition).
