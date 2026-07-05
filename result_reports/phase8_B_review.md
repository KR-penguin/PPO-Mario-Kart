# Phase 8-B 코드 리뷰 — 트로피 이미지 + 승리 이펙트

**변경 파일**: `rendering/celebration.py`, `tests/test_celebration.py` (신규)
**테스트**: 40 passed (기존 35 + 신규 5)

---

## A. 코드 흐름 / 의도

`Celebration._draw_victory` 가 승리 시 표시하는 화면에 **트로피 이미지** 추가.

```
Before                          After
────────                        ────────
가장자리 깜빡임                   가장자리 깜빡임
confetti                        confetti
"승리!" 펄스 글자 (가운데)        트로피 펄스 이미지 (가운데 위)
                                "승리!" 펄스 글자 (가운데 아래)
```

- 트로피 PNG: `assets/ui/trophy.png` (740×740, RGBA) → `TROPHY_DISPLAY_SIZE = 240` 으로 smoothscale.
- 위치: `(WIDTH/2, HEIGHT/2 - 180)` — 글자 위쪽 180px.
- 글자 위치 조정: `HEIGHT/2 + 40` (이전 `HEIGHT/2`) — 트로피와 안 겹치게 살짝 아래로.
- 펄스 강도: 트로피 5% + 위상 0.20 / 글자 10% + 위상 0.25 → 글자가 더 강조.

---

## B. 코드 품질

### Lazy load 패턴
- `Celebration.__init__` 에서 로드 안 함 (학습 모드처럼 display 없는 환경 보호).
- 첫 `_draw_victory` 호출 시 `_load_trophy` → 1회 디스크 I/O + smoothscale.
- 캐시: 두 번째부터 같은 surface 반환.

### Fallback
- 파일 없거나 pygame.error 발생 시 sentinel (1×1 surface) 저장 → `if trophy.get_width() > 1:` 가드로 그리기 스킵. 게임 동작은 정상.

### SRP / OCP
- Celebration 의 책임은 "승리/패배 이펙트 렌더" 그대로. 트로피는 victory 화면의 한 요소로 추가.
- defeat 경로는 변경 X.

### 네이밍
- `TROPHY_PATH`, `TROPHY_DISPLAY_SIZE` 상수화. magic number 회피.

### 테스트 (신규 5)
- `test_trophy_loads_if_file_exists`: 실제 파일에서 정확한 size 로드
- `test_trophy_fallback_when_missing`: monkeypatch 로 잘못된 경로 → sentinel
- `test_trophy_cached`: 두 번 호출 시 같은 surface
- `test_celebration_victory_runs_without_error`: 5 frame 정상 그리기
- `test_celebration_defeat_runs_without_error`: defeat 경로도 정상

### Why 주석
- "sentinel" 패턴 설명 (1×1 더미로 fallback 후 가드).
- 트로피 펄스 강도 < 글자 펄스 강도 — "글자 강조" 의도 명시.

---

## C. Critical Path

### 성능
- 트로피 smoothscale 매 frame (240±5%). 240×240 작은 surface 라 ~0.1ms 영향 미미.
- 더 최적화하려면 펄스 단계별 surface 캐시 가능하지만 ROI 낮음.

### 데이터 정합성
- 게임 로직 영향 X (순수 시각).
- `Celebration` 객체 lifetime 동안 trophy 캐시 유지 — competition 재실행 시 다시 생성되더라도 안전.

### 보안 / 안전
- 외부 입력 없음. 파일 경로 하드코딩.

---

## D. 새 라이브러리 / 학습 포인트

- 신규 라이브러리 X.
- pygame.image.load / convert_alpha / smoothscale 기존 패턴 재사용.
- pytest fixture autouse + pygame.font.init 조합 (이전 테스트는 font 안 썼음).

---

## E. 리팩토링 / 개선 잔여

1. **펄스 surface 캐시**: 사인파 단계별로 transform 결과 캐시 가능 (메모리 vs CPU 트레이드).
2. **DPI 대응**: TROPHY_DISPLAY_SIZE 가 hardcoded 240. 향후 화면 비율에 따라 동적 산정 권장.
3. **defeat 화면에도 시각 효과**: 현재 회색 글자만. 패배 트로피 아이콘 (회색조) 추가 검토 가능 (요구 X).

---

## F. 사용자 직접 작업 / 검토

1. **시각 확인**:
   ```powershell
   python main.py
   ```
   메뉴 → 경쟁 → 승리 → 트로피 + "승리!" 글자 동시 표시 확인.
2. **테스트**: `pytest tests/` → 40 passed.

다음 단계: 8-C (차 선택 UI + `game/session.py`).
