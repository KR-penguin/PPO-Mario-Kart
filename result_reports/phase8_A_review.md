# Phase 8-A 코드 리뷰 — CP 순서 검증 (역주행 방지)

**변경 파일**: `game/env.py` (5 곳), `tests/test_checkpoint_order.py` (신규, 8 케이스)
**테스트 결과**: 35 passed in 1.45s (기존 27 + 신규 8)

---

## A. 코드 흐름 / 의도

`RacingEnv` 의 CP 추적 자료구조를 `set` → `list` 로 변경하고, "다음 기대 CP" 검사를 추가.

### Before
```python
self._checkpoints_hit: set = set()
...
if cp_idx is not None and cp_idx not in self._checkpoints_hit:
    self._checkpoints_hit.add(cp_idx)                # 순서 무관
    self._new_checkpoint_this_step = True
```
→ 0, 2, 1 순서로 통과해도 lap 인정. **역주행 방지 X**.

### After
```python
self._checkpoints_hit_in_order: list = []
...
if cp_idx is not None and cp_idx not in self._checkpoints_hit_in_order:
    expected_next = len(self._checkpoints_hit_in_order)
    if cp_idx == expected_next:
        self._checkpoints_hit_in_order.append(cp_idx)
        self._new_checkpoint_this_step = True
    else:
        # 무시 — 보상 X, lap 인정 X
        print(f"[checkpoint] X 순서 어긋남: #{cp_idx} (다음 기대: #{expected_next})")
```

다른 변경점:
- `cp_progress` (obs) 가 `len(list) / N` 로 계산 — 의미 동일
- `all_cps_hit` 가 list 길이 비교 — 의미 동일
- lap 완료 시 `list.clear()` — 의미 동일
- minimap overlay 의 `checkpoints_hit` 는 `set(list)` 변환 (Minimap UI 변경 X)

---

## B. 코드 품질

### 예외 / SOLID
- 단일 책임 유지: env 가 cp 순서 관리, Track 은 단순 픽셀 조회 (검사 X)
- 어긋난 CP 는 **무시** 정책 (페널티 X) — reward function 의 단일 책임 보호. 보상 가중치 변경 없이 lap 인정만 차단.
- 어긋난 CP 도 한 lap 안에 정상 순서로 다시 진입 가능 (학습 환경 유연성)

### 네이밍
- `_checkpoints_hit_in_order` — 이름이 "순서 보장" 의도를 직접 표현
- `expected_next` — 의도 명시

### 중복 / 중첩 / 가독성
- 추가 한 단 nesting (`if expected_next`), 4줄 늘어남. 가독성 손실 없음.

### 테스트
- **8 신규 케이스** — Mock track 으로 Env 의 cp 추적만 격리 검증:
  - in-order 통과 (0→1→2)
  - out-of-order 무시 + 정상 순서 복귀
  - 첫 CP 가 0 이 아니면 무시
  - 같은 CP 반복 통과 시 한 번만
  - new_checkpoint_this_step 신호가 in-order 에서만 True
  - lap 인정: 모든 CP in-order + 정방향
  - 역방향 진입 lap 거절 (기존 forward_facing 가드 보호)

### Why 주석
- 변수 정의에 "어긋난 CP 는 무시(append 안 함, 보상 X)" 명시
- 정책의 합리화: "한 lap 안에서 다시 정상 순서로 돌아오면 그때부터 다시 진행 가능"

---

## C. Critical Path

### 학습 모델 호환성
- **obs shape 변화 X** (cp_progress 계산식만 변경, 의미 동일)
- **reward 가중치 변화 X**
- **단**: 어긋난 CP 로는 이제 보상 X → 학습 도중 우연히 어긋난 순서로 통과해 보상받던 경우 사라짐. 학습 곡선 약간 변할 수 있음.
- ppo_racing_model.zip 그대로 사용 가능 (추론 시 동작 동일)

### 트랙 의존성 (사용자 주의 ⚠)
- 현재 `Track._detect_checkpoints` 가 **픽셀 스캔 순서** (top-left → bottom-right) 로 CP cluster ID 부여.
- 트랙 디자인에 따라 detect 순서가 *주행 순서와 다를 수 있음*.
- 현재 `assets/tracks/track.png` 의 detect 순서가 실제 주행 순서와 맞는지는 **사용자가 직접 한 lap 운전해 보고 검증** 필요.
- 만약 detect 순서가 틀렸다면: 어떤 정상 주행도 lap 인정 X → 즉시 발견.
- **8-D 에서 JSON 메타로 사용자가 명시적 순서 지정 가능하게 확장 예정.**

### 데이터 정합성
- 이미 진행된 ranking DB 의 lap_time 기록은 영향 없음 (이미 끝난 게임).
- competition 모드의 AI 와 사용자 모두 같은 규칙 적용 — 공정.

### 보안 / 성능
- O(N_CHECKPOINTS) 추가 비용 (`in` 검사 + len) — 3개라 무시 가능.

---

## D. 새 라이브러리 / 학습 포인트
- 신규 라이브러리 X. 표준 list 자료구조 + 기존 mock 패턴.

---

## E. 리팩토링 / 개선 잔여

1. **CP 순서 데이터 흐름**: 현재는 detect 순서가 곧 정답 순서 — 트랙 변경 시 깨질 위험.
   8-D 에서 JSON 의 `checkpoint_order` 필드로 명시화 예정.
2. **로그 폭주 방지**: 어긋난 CP 픽셀 위 머무르면 매 frame `[checkpoint] X 순서 어긋남` 출력.
   현재는 `not in list` 조건이 막아주지만, 다른 어긋난 CP 진입 시 매번 출력. 향후 throttle 필요할 수도.
3. **CP 미통과 보고**: 사용자가 출발선 도착 시 "어떤 CP 빠뜨렸는지" UI 표시 — 디버깅 편의.

---

## F. 사용자 직접 작업 / 검토

1. **트랙 CP 순서 검증 (필수)**:
   ```powershell
   python main.py
   ```
   메뉴 → 솔로 → 한 lap 정상 주행 시도. 콘솔에 `[checkpoint] #0, #1, #2` 순서대로 찍히는지 확인.
   - 만약 순서가 뒤죽박죽 (예: #2 먼저 찍힘) → 트랙의 CP 배치 검토 필요. 8-D 가 해결.

2. **테스트 실행**:
   ```powershell
   pytest tests/
   # 35 passed
   ```

3. **결정 필요 (다음 단계)**: 트랙 CP 순서 자동 검출 결과가 의도와 맞으면 그대로, 안 맞으면 8-D 우선 처리 후 8-B 로 진행. 일단 사용자 명시적 stop 없으면 8-B 진행.
