# Phase 8 — 맵/차 선택, 6인전, 학습 슬롯, 맵 에디터, 웹 전환

## 0. 전체 전략 (한 문장)
**맵·차·AI 등 "선택 대상"을 모두 자산화하고 (파일/슬롯/JSON)**, main 메뉴에서 dispatch 만 하도록 만든 뒤, 새 게임모드(`map_editor`)와 6인전을 추가하고 마지막에 pygbag 으로 웹 빌드.

---

## 1. 사용자 요구 12건 → 9 sub-phase 매핑

| # | 사용자 요구 | sub-phase |
|---|---|---|
| 1 | CP 3개 순서대로 → 역주행 방지 | **8-A** |
| 2,9,10,11,12 | 맵 에디터 + 저장 + 선택 + 모드에서 사용 | **8-D, 8-E** |
| 3 | 웹사이트 전환 | **8-I** (마지막) |
| 4 | 50/75/100만 학습 AI → easy/med/hard | **8-F** |
| 5 | competition 6인전 (1 easy, 2 med, 2 hard + 플레이어) | **8-G** |
| 6 | 승리 이펙트에 트로피 사진 | **8-B** |
| 7 | main menu 에서 map editor 선택 | **8-E** 안에 |
| 8 | multi processing 학습 가속 | **8-H** |
| 13 | 차 선택 (yellow/blue/black/white) | **8-C** |

---

## 2. Phase 8 sub-phase 분할 (순서대로 진행, 각 끝에 review + d2 + done.vbs)

### 8-A — CP 순서 검증 (역주행 방지) [작음, 30 LOC]
- `env.py`: `_checkpoints_hit: set` → `_checkpoints_hit_in_order: list`. 새 CP 도달 시 `expected = len(...)` 인덱스 일치 시에만 추가.
- 순서 어긋난 CP 는 무시 (페널티 X, 그냥 lap 인정 안 됨).
- CP 인덱스는 `Track._detect_checkpoints` 가 반환하는 순서 (현재 픽셀 스캔 순) → **맵 파일 메타에 순서 정의 필요** (8-D 와 연결).

### 8-B — 트로피 이미지 + 승리 이펙트 [작음, 30 LOC]
- `assets/ui/trophy.png` 이미 있음.
- `rendering/celebration.py` 의 `_draw_victory`: 펄스 글자 위쪽에 트로피 이미지 (180×180) 추가. confetti 와 겹치게 중앙 배치.
- 패배 화면은 변경 X.

### 8-C — 차 선택 UI [중간, 100 LOC]
- 메뉴 항목: **"차 선택"** 추가 (`car_select` 라우트).
- `ui/car_select.py` 신규: 4 PNG 미리보기 + 좌우 화살표/버튼 → 선택 시 글로벌 상태에 저장.
- 상태 저장 위치: 새 모듈 `game/session.py` — 현재 차 색, 현재 맵 경로 등 런타임 선택.
- `rendering/sprite.py:PLAYER_COLOR` 가 fixed → session 에서 읽도록 변경.
- solo/competition/test 모드의 사용자 차 색이 session 값 사용.

### 8-D — 맵 시스템 (포맷 + 로더 + 선택 UI) [큼, 200 LOC]
- **포맷**: `assets/tracks/<name>.png` + `assets/tracks/<name>.json` 쌍.
  - PNG: 픽셀 색 (도로/벽/CP/골) — 기존 규약 유지
  - JSON: `{"name": ..., "start_angle": 90.0, "checkpoint_order": [(cx,cy), ...]}`
    - `checkpoint_order` 가 8-A 의 순서 ground truth
- `game/map_loader.py` 신규: png+json 묶어 로드, `MapData` dataclass 반환.
- `Track` 가 `MapData` 받게 변경 (image_path 만 받던 거 → MapData).
- `RacingEnv(track_path=...)` → `RacingEnv(map_name=...)` 로 변경, 내부에서 loader 사용.
- 기존 `track.png` / `track2.png` / `track4.png` 는 default JSON 자동 생성 마이그레이션 스크립트 (`tools/migrate_tracks.py`).
- 메뉴 항목: **"맵 선택"** → `ui/map_select.py` (그리드 미리보기 + 화살표).
- `session.current_map` 에 저장. solo/competition/test 가 read.

### 8-E — 맵 에디터 [큼, 300 LOC]
- 메뉴 항목: **"맵 에디터"** → `modes/map_editor.py`.
- UI: 좌측 캔버스 (확대/축소), 우측 도구 패널.
- 도구: 도로 브러시 (회색), 벽 (검정/잔디 base color), CP (진회색), 골 (초록), 지우개, 브러시 크기 슬라이더.
- 추가 도구: **CP 순서 지정** — CP 색칠 후 cluster 자동 검출 → 사용자가 클릭 순서대로 매기기.
- **출발 방향 설정**: 골 라인 위 화살표 끌어 회전 → JSON `start_angle`.
- "저장" 버튼: 이름 입력 → `assets/tracks/<name>.png` + `<name>.json` 동시 저장.
- "불러오기": 기존 맵 편집.
- mouse + keyboard 만. 게임패드 X (불필요한 복잡도).

### 8-F — 학습 슬롯 (easy/medium/hard) [중간, 80 LOC]
- 학습 시 `CheckpointCallback` 의 결과물에서 50만/75만/100만 step zip 을 식별.
- 학습 종료 후 자동 복사:
  - `ppo_racing_model_500000_steps.zip` → `assets/ai/easy.zip`
  - `750000_steps.zip` → `medium.zip`
  - `1000000_steps.zip` → `hard.zip`
  - 각각 대응하는 vecnormalize pkl 같이 복사.
- `config/training.py` 에 `AI_SLOTS = {"easy": 500_000, "medium": 750_000, "hard": 1_000_000}`.
- 모델 로드 헬퍼: `modes/ai_loader.py:load_slot("easy") -> (PPO, normalize_fn)`.
- competition (8-G) 가 사용.

### 8-G — 6인전 competition [중간, 150 LOC]
- `modes/competition.py` 재작성.
- 차 구성: 사용자 1 + easy 1 + medium 2 + hard 2 = 6.
- AI 5개 인스턴스 (각 자기 env). 5 env step / frame → 약간 무거움, 측정 필요.
- 색 배치: 플레이어 = session 선택색, AI 5명 = 나머지 3색 + 2색 중복 허용.
  - **결정 필요**: 색 중복 OK 인지 OR 별도 색 5개 추가 PNG 필요한지 (아래 §3).
- 순위 추적: `lap_count` + `frames`. 5바퀴 다 채운 차 순으로 finishing_order 에 추가.
- 결과 화면: 1~6위 표 + 사용자 위치 강조. 1위면 트로피 celebration, 그외 다른 색 + 라벨.
- 미니맵: 6대 다 표시 (현재는 2대용 색 처리만 — 미세 수정).

### 8-H — Multiprocessing 학습 가속 [작음~중간, 50 LOC]
- 현재 `N_ENVS=4` (`SubprocVecEnv`). CPU 코어 수 기반 자동 산정.
- `config/training.py`: `N_ENVS = max(4, os.cpu_count() - 1)`.
- 추가: `n_steps` 와 `batch_size` 자동 조정 (n_envs 커지면 rollout size 도 커짐).
- BFS / track surface 가 subprocess 마다 따로 init → 약 700ms × N_ENVS 시작 오버헤드. 한 번만이라 무시.
- 측정: 학습 throughput (steps/sec) before/after 비교, review 에 기록.
- 옵션: `vec_env_cls=SubprocVecEnv` 의 `start_method="spawn"` 명시 (Windows 호환).

### 8-I — 웹 전환 [매우 큼, 별도 phase 권장]
- **pygbag** 사용: pygame → WASM 변환. `pip install pygbag` → `python -m pygbag main.py`.
- 제약사항 (사용자 검토 필요):
  - **stable-baselines3 / torch 가 WASM 동작 X** → AI 학습/추론 부분 제거 또는 onnx 변환.
  - 학습 모드는 웹에서 비활성, 사전 학습된 모델만 onnx 로드 후 추론.
  - SQLite ranking → 브라우저 IndexedDB or 외부 API.
  - 파일 I/O (맵 저장) → 브라우저 storage / 다운로드 트리거.
- **8-I 는 별도 phase 로 분리 권장** — 변경 폭이 8-A~H 합보다 크고 동작 보존 어려움.

---

## 3. 내가 결정/검토/답변 필요한 부분 ❓

> 사용자가 "스톱 없이 진행" 요청했으므로, 합리적 디폴트로 가되 review 에 명시.

| 항목 | 디폴트 결정 | 비고 |
|---|---|---|
| **맵 파일 포맷** | PNG + JSON 메타 (8-D §) | JSON 만으로 가는 것도 가능하지만 그림판 호환성 손실 |
| **CP 순서 정의 위치** | JSON 의 `checkpoint_order: [{id, x, y}]` 배열 인덱스 = 순서 | 자동 검출 픽셀 스캔 순서 ≠ 사용자 의도일 수 있음 |
| **6인전 색 중복** | 허용 (PNG 4개로 5 AI 처리: 1 easy=yellow, 2 med=blue/blue, 2 hard=black/black) | 추가 PNG 요청은 사용자가 원할 때만 |
| **출발 방향** | JSON `start_angle` 필수. 기본값 90°(↑) | 에디터에서 골 라인 위 화살표로 설정 |
| **맵 에디터 입력** | 마우스 + 키보드만 | 게임패드는 그림 그리기 비효율 |
| **학습 슬롯 자동 복사 시점** | 학습 종료 시 (`train.py` 끝) | 학습 도중 hook 추가하면 복잡 |
| **competition AI 다양성** | 5 AI 모두 같은 stochastic policy + 다른 spawn jitter | 비결정성으로 5 AI 가 다른 궤적 |
| **웹 전환** | 별도 phase (Phase 9) 로 분리 | 8 안에서 끝내려면 phase 8 일정 폭증 |

---

## 4. 핵심 추가 내용 (새 라이브러리/패턴)

- **`json` 표준 라이브러리** — 맵 메타데이터 직렬화
- **`dataclasses`** — `MapData`, `Session` 상태 모델링
- **새 패턴**: **Registry pattern** (맵/AI 슬롯/차 색을 디렉토리 스캔 → 동적 선택지)
- **새 패턴**: **State holder** (`game/session.py` — singleton 식 글로벌 선택 상태)
- **pygbag** (8-I 만) — pygame WASM 변환기

> SOLID
> - **SRP**: `MapData` (포맷) ≠ `MapLoader` (디스크 I/O) ≠ `Track` (런타임 픽셀 조회)
> - **OCP**: 새 맵 추가 = PNG+JSON 만. 코드 변경 X
> - **DIP**: `RacingEnv` 가 `MapData` 인터페이스만 의존 (포맷 변경 시 loader 만 수정)

---

## 5. 리스크 / 주의

1. **CP 순서 변경 → 학습된 모델 무효화 가능성** (8-A): obs 안 cp_progress 의미는 같지만 reward 신호 흐름이 약간 바뀜. 재학습 권장.
2. **6인전 frame budget**: 6 env step / frame, 60 FPS 유지 가능한지 측정 필요. 무거우면 AI step 을 매 frame 이 아니라 격 frame.
3. **맵 에디터 UI 복잡도**: 그림판 수준 도구 풀세트는 phase 8 안에 무리. **MVP**: 4 brush + 지우개 + CP 순서 + 출발 방향 + 저장/불러오기. 확대/축소 기본만.
4. **VecNormalize stats 의 맵 의존성**: 맵 마다 다른 stats 필요할 수 있음. 일단 default map 의 stats 만 사용 (다른 맵에서 약간 비최적), 측정 후 결정.
5. **웹 전환 (8-I)**: torch 미지원이 치명적. 학습된 정책을 onnx export → onnxruntime-web 추론으로 변환해야 하는데 sb3 → onnx 가 직접 지원 X (수동 변환). 별도 phase 로 분리 강력 권장.

---

## 6. 산출물 (각 sub-phase 별)

각 8-X 끝나면:
- `result_reports/phase8_<X>_review.md` (A~F 6항목)
- `result_reports/phase8_<X>.d2` (변경 포커싱)
- `done.vbs` 실행

phase 8 마지막 (8-H 끝):
- `result_reports/phase8_review.md` (통합)
- `result_reports/phase8.d2` (전체 아키텍처 after)
- `공부.md` 갱신 X (RL 본체 변화 미미. 단, 8-G 의 다중 정책 평가만 1줄 추가 가능)

---

## 7. 진행 순서 확정 (의존성 기반)

```
8-A (CP 순서)         ─ 독립, 작음, 먼저 처리
8-B (트로피)           ─ 독립, 매우 작음
8-C (차 선택)          ─ session.py 도입 → 8-D, 8-G 의존
8-D (맵 시스템)        ─ 8-A 의 CP 순서가 JSON 으로 들어옴
8-E (맵 에디터)        ─ 8-D 의 포맷에 의존
8-F (학습 슬롯)        ─ 독립
8-H (multiprocessing)  ─ 독립, 8-F 학습 전에 들어가야 효과 측정 가능
8-G (6인전)            ─ 8-C (차 색), 8-F (AI 슬롯) 의존 → 가장 마지막
[8-I (웹 전환)]        ─ 별도 phase 9 로 분리 권장
```

**제안 진행 순서**: 8-A → 8-B → 8-C → 8-H → 8-F → 8-D → 8-E → 8-G → (승인 후) Phase 9 = 웹 전환

---

## 8. 다음 행동

승인 받으면 **8-A 부터 차례로 진행**. 각 sub-phase 끝마다:
1. 코드 + 테스트 작성
2. `result_reports/phase8_X_review.md` + `.d2` 작성
3. 변경사항 검토 및 `done.vbs`
4. 다음 sub-phase 로 (사용자 명시적 stop 없으면 stop 하지 말라는 환경 설정 따름)
