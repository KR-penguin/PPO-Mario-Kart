# Phase 8-G 코드 리뷰 — 6인전 competition

**변경 파일**:
- `modes/competition.py` — 1:1 → 6인전 완전 재작성
- `tests/test_competition_helpers.py` (신규, 6 케이스)

**테스트**: 84 passed (기존 78 + 신규 6)

---

## A. 코드 흐름 / 의도

### 구성
```
플레이어 1명 + AI 5명 = 총 6대
AI_LINEUP = ["easy", "medium", "medium", "hard", "hard"]  (1+2+2)
```

### 데이터 모델
```python
@dataclass
class Racer:
    name: str
    env: RacingEnv
    color: tuple
    is_player: bool
    model: PPO | None     # AI 만
    normalize: Callable   # AI 만 (vec stats)
    slot: str            # 'player' / 'easy' / 'medium' / 'hard'
    finished_frame: int | None
    last_lap: int
```

### 전체 흐름
```
_setup_racers(screen, clock):
  ├─ 슬롯 가용 검사 (easy/medium/hard 6 파일)
  ├─ load_slot 캐시 (medium 1번만 로드, hard 1번만)
  ├─ session.car_color → 플레이어 색
  ├─ _assign_ai_colors(player, n=5) → AI 5색 (중복 허용)
  ├─ 6 RacingEnv() 인스턴스 + reset (BFS 6회 — ~6초)
  └─ _stagger_spawn(racers) — y 방향 ±90 px 분산

play_competition main loop:
  카운트다운 (3-2-1-Go!) → step:
    - 사용자 step (device.get_action)
    - 5 AI step (model.predict + normalize)
    - 각 차 terminated → finished_frame 기록
  사용자 종료 또는 6명 완주 → show_result:
    - celebration: 1위면 victory (트로피), 그 외 defeat
    - celebration 끝나면 _draw_result 순위표 overlay
  R/B → restart(): 모든 env reset + stagger
```

### 결과 표
- celebration 위에 반투명 검정 overlay + 순위 6줄
- 사용자 행 ★ + 빨강 배경
- 완주: "<frames>f (<seconds>s)"
- 미완주: "<lap>/5랩"

---

## B. 코드 품질

### SOLID
- **SRP**: `_setup_racers` (생성), `_stagger_spawn` (위치), `_draw_result` (UI), `play_competition` (루프). 함수당 30-80 LOC.
- **OCP**: AI_LINEUP 리스트 변경만으로 구성 변화 가능 (예: ["hard"] × 5 hardcore mode).
- **DIP**: 사용자/AI 의 차이가 `Racer.is_player` flag + `model`/`normalize` 의 nullable. 동질화된 step loop.

### 슬롯 캐시
```python
slot_cache = {}  # slot 이름 → (model, normalize)
for slot in AI_LINEUP:
    if slot not in slot_cache:
        slot_cache[slot] = load_slot(slot)   # 1회만
```
- medium 2개 / hard 2개가 같은 모델 + 같은 stats 공유.
- stochastic policy (deterministic=False) 라 같은 모델이라도 다른 경로.

### Spawn 안전 처리
```python
new_y = car.y + offset
if not track.is_off_track(car.x, new_y):
    car.y = new_y
```
도로 밖이면 fallback (원위치 유지). 차 겹쳐도 카운트다운 후 분산.

### 결과 우선순위
1. `celebration.active` → 펄스 글자 + 트로피 또는 어두운 화면
2. `show_result and not celebration.active` → 순위표

→ celebration 끝나야 표 보임. 사용자가 결과 확인 가능.

### 테스트 (신규 6)
- `AI_LINEUP` 구성 (1 easy + 2 medium + 2 hard)
- `_assign_ai_colors` 가 플레이어 색 제외 / cycle / 옵션 외 색 fallback
- `Racer` dataclass default
- `COUNTDOWN_SCHEDULE` 합 (210 frames)

---

## C. Critical Path

### 성능 (가장 중요) ⚠
- 6 env step / frame. 각 env 는 collision substep (~1px 단위) + sensor (5 raycast) + reward.
- AI 5개 model.predict + normalize.
- PPO MlpPolicy 의 forward pass: torch CPU ~3ms 추정 (작은 MLP).
- 합산: 6 × 3 + 5 × 3 = 33ms / frame → 30 FPS 한계 근처. **테스트 필요**.
- 만약 60 FPS 못 맞추면: AI step 을 격 frame (30 Hz). MVP 단계에선 frame skip 도입 검토.

### 메모리
- 6 RacingEnv = 6 track surface (5860×3160×3 bytes = 55 MB × 6 = 330 MB).
- 6 Pathfinder BFS distance map: 작음 (~100 KB × 6).
- 3 PPO 모델 (slot_cache): ~10 MB × 3 = 30 MB.
- 합산 ~400 MB. 8 GB RAM 시스템에서 OK.

### 학습 모델 의존
- `assets/ai/easy.zip` 등이 없으면 명시적 메시지 + 메뉴 복귀 (`_setup_racers` 가 None 반환).
- 사용자는 학습 1회 또는 `export_slots()` 호출 필요.

### 버그 가능 지점
- AI 가 `AI_RACE_TIMEOUT_FRAMES` 넘어서면 단순 멈춤 (이전 코드처럼 reset 안 함). 사용자 게임 진행 보호.
- 사용자 미완주 + 6 AI 다 끝나면 → show_result 자동 트리거 (`finished_count >= 6` 분기, 단 player.finished_frame 가 None 이면 등수=6).

### 데이터 정합성
- 6 env 가 독립적 — 한 env reset 가 다른 env 영향 X.
- session.car_color 변경 시 다음 게임부터 반영.

### 보안
- 외부 입력 없음.

---

## D. 새 라이브러리 / 학습 포인트

- 신규 라이브러리 X.
- 학습 포인트: **멀티 에이전트 추론** — 같은 모델 인스턴스를 여러 env 에서 호출. PPO 의 predict 가 stateless 라 안전.

---

## E. 리팩토링 / 개선 잔여

1. **frame skipping**: 60 FPS 실측 후 필요 시 AI predict 를 격 frame (action repeat).
2. **사용자 진행도 표시**: 현재 lap counter HUD 는 사용자 env 만 표시. 다른 차들의 lap 도 mini-leaderboard 로 좌상단 표시 가능.
3. **AI 차 미니맵 색**: 6대 미니맵 표시 — 색 중복으로 헷갈릴 수 있음. AI 마다 다른 도형 (사각/삼각/원) 검토.
4. **결과 후 자동 메뉴 복귀**: 현재는 R 키만. 일정 시간 후 자동 메뉴 복귀 옵션 검토.
5. **`_load_normalizer` 잔재 제거**: 새 competition.py 에는 없음 — clean.

---

## F. 사용자 직접 작업 / 검토

1. **6인전 실행**:
   ```powershell
   python main.py
   ```
   메뉴 → 경쟁 → 로딩 화면 (5-10초) → 카운트다운 → 6대 경주

2. **FPS 측정**: F1 키로 디버그 HUD 켜고 FPS 확인. 60 미만이면 frame skipping 필요.

3. **AI 다양성 확인**: 5 AI 가 같은 슬롯 (medium 2개 등) 사용해도 stochastic 으로 서로 다른 경로 그리는지.

4. **테스트**: `pytest tests/` → 84 passed.

다음 단계: Phase 9 (웹 전환 — pygbag).
