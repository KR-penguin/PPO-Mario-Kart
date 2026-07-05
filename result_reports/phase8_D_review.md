# Phase 8-D 코드 리뷰 — 맵 시스템 (PNG + JSON 메타)

**신규/변경 파일**:
- `game/map_loader.py` (신규) — `MapData` dataclass + load/save/list
- `game/track.py` — `Track(map_data=...)` 지원, `_detect_checkpoints` 가 `checkpoint_order` 우선
- `game/env.py` — `RacingEnv(map_name=..., track_path=...)` + 인스턴스별 `start_angle`
- `game/observation.py` — `start_angle` 인자 추가 (default 는 config)
- `game/session.py` — `current_map` 필드
- `assets/tracks/track.json` (신규) — default 트랙 메타
- `ui/map_select.py` (신규) — 맵 선택 UI
- `modes/__init__.py` — DISPATCH 에 `map_select`
- `ui/menu.py` — "맵 선택" 항목
- `tests/test_map_loader.py` (신규, 9 케이스)
- `tests/test_checkpoint_order.py` — fixture 에 `start_angle` 추가

**테스트**: 69 passed (기존 60 + 신규 9)

---

## A. 코드 흐름 / 의도

### 맵 포맷
```
assets/tracks/<name>.png    # 픽셀 색 규약 (기존 그대로)
assets/tracks/<name>.json   # 메타데이터:
{
  "name": "track",
  "start_angle": 90.0,
  "checkpoint_order": [
    {"x": 1910, "y": 781},
    {"x": 4568, "y": 1434},
    {"x": 2310, "y": 2398}
  ]
}
```

### 데이터 흐름
```
load_map(name)
  ├─ PNG 존재 확인 (없으면 FileNotFoundError)
  ├─ JSON 있으면 파싱 → start_angle / checkpoint_order
  └─ JSON 없거나 파싱 실패 → default (90.0, [])
       → MapData

Track(map_data=MapData)
  └─ checkpoints @property
       ├─ map_data.checkpoint_order 있으면 그대로 반환
       └─ 없으면 기존 _detect_checkpoints (픽셀 스캔)

RacingEnv(map_name=...)
  ├─ map_loader.load_map → Track(map_data=)
  ├─ self.start_angle = map_data.start_angle
  └─ reset(): car.angle = self.start_angle (예전 config.START_ANGLE)
  └─ _alignment(car_angle, self.start_angle)
```

### Session 통합
- `session.current_map: str = "track"` 추가.
- `RacingEnv.__init__` 가 `map_name` 미지정 시 `session.current_map` 조회.
- `ui/map_select.py` 가 메뉴에서 호출 → `session.current_map` mutate.

### 기존 호환
- `Track(image_path="...")` 그대로 동작 (map_data=None 일 때).
- `RacingEnv()` 인자 없이 호출 시 session 의 default ("track") 사용 — 자동 마이그레이션.
- `observation.build(car, track)` 기존 호출도 OK (start_angle=None → config 값).

---

## B. 코드 품질

### SOLID
- **SRP**: `MapData` = 데이터, `map_loader` = I/O, `Track` = 픽셀 조회. 책임 분리.
- **OCP**: 새 맵 추가 = PNG + (선택) JSON. 코드 변경 X.
- **DIP**: `RacingEnv` 가 구체 PNG 경로 대신 `MapData` 인터페이스에 의존. `Track` 가 `MapData` 인터페이스에 의존.

### 예외 처리
- PNG 없으면 명확한 `FileNotFoundError`.
- JSON 파싱 실패 → 경고 + default 메타 (silent fallback 아님, 로그 남김).
- 환경에서 `map_name` 잘못된 경우 → 기본 트랙으로 폴백 + 경고.

### 네이밍
- `MapData` 명사 (값 객체)
- `load_map`, `save_map`, `list_maps` 동사 일관
- `map_paths` 헬퍼 — return (png_path, json_path)

### 중복
- `start_angle` 가 config 상수와 env 인스턴스 필드 두 군데. config 는 default, env 는 동적 — 의도된 분리.

### 테스트 (신규 9)
- `list_maps`: 비어 있음 / PNG 감지
- `load_map`: JSON 없음 / 정상 JSON / 깨진 JSON / PNG 없음 (예외)
- `save_map`: PNG+JSON 양쪽 저장
- `Track` + `MapData`: checkpoint_order 그대로 반환
- 실제 `assets/tracks/track.json` 검증 (1910, 4568, 2310 좌표 포함)

---

## C. Critical Path

### 학습 호환성 ⚠
- `observation.build(start_angle=)` 가 인자 추가됐지만 default 값으로 기존 호환.
- **단**: 학습된 모델은 start_angle=90 fixed 가정 학습됐음. 다른 start_angle 의 새 맵에서 사용하면 forward_alignment obs 의 의미가 달라져 학습된 정책의 성능 저하 가능.
- **해결**: 새 맵으로 게임할 땐 동작은 정상이지만, AI 가 잘 못 달릴 수 있음. 새 맵에서는 새로 학습 권장 (사용자 안내).

### 모델 zip / VecNormalize stats 호환
- obs shape 동일 (14) — 학습 모델 zip 호환.
- 새 맵에서도 정규화 stats 의미 비슷 (track 좌표 정규화는 width/height 라 맵마다 다름).

### default track.json 자동 생성 X
- 일부러 자동 생성 안 함 — 사용자가 JSON 을 의도적으로 작성하거나 에디터(8-E)로 만드는 방식.
- 본 phase 에서 default 트랙 JSON 하나 만들어둠 (`assets/tracks/track.json`) — 자동 검출 결과와 동일한 좌표라 동작 변화 X.

### 성능
- `load_map`: JSON 파싱 1ms 미만.
- `list_maps`: `os.listdir` 한 번.
- Track 생성 비용은 PNG 로드가 절대적 — 변화 없음.

### 보안
- JSON 파싱 실패가 silent 가 아니라 로그 + fallback — 사용자가 의도 파악 가능.
- 외부 trusted asset 만 로드 (assets/tracks/) — 임의 경로 X.

---

## D. 새 라이브러리 / 학습 포인트

- 표준 `json` 만 사용.
- **공부 포인트**: 환경 정의 (gym Env) 가 외부 데이터로 매개변수화될 때 obs 디자인 영향:
  - obs shape 보존 → 학습된 모델 호환
  - obs *의미* 보존 → 정책 성능 보존
  - start_angle 같은 map 메타가 obs 의미를 바꾸면 → 정책 transfer 어려움

---

## E. 리팩토링 / 개선 잔여

1. **`config.game.START_ANGLE` 의존성 잔여**: `observation.py` 가 default 로 참조. 향후 RacingEnv 단일 source 로 전환 가능.
2. **MapData 검증**: PNG 크기, CP 좌표가 PNG 안 픽셀인지 등 검증 X. 잘못된 JSON 으로 깨질 가능성.
3. **맵 메타에 더 많은 정보**: 예) 트랙 길이, 예상 lap time, 작성자, 난이도 점수 등. 향후 확장.
4. **맵 미리보기 캐시**: 매번 PNG 전체 → 작은 thumbnail. 큰 PNG(5860×3160) smoothscale 이 1초 이상 걸릴 수 있음. 사용자가 첫 진입 때만 무거움.

---

## F. 사용자 직접 작업 / 검토

1. **시각 확인**:
   ```powershell
   python main.py
   ```
   - 메뉴 → 맵 선택 → 3장 (track / track2 / track4) 미리보기 + 좌우 이동 + 확정
   - 맵 선택 후 솔로 → 선택된 맵에서 주행 (현재는 track2/track4 에 JSON 없어서 자동 검출 → CP 순서 우연히 맞아야 함)

2. **track.json 의 CP 순서 확인 (필수)**:
   - 현재 `assets/tracks/track.json` 은 자동 검출 좌표 그대로. 즉 8-A 이전과 동일 의도.
   - 사용자가 의도와 다른 순서를 원하면 JSON 직접 편집 또는 8-E (에디터) 에서 수정.

3. **track2 / track4 JSON 만들기 (선택)**:
   - 두 트랙은 JSON 없음 → 자동 검출. 의도와 맞으면 OK. 안 맞으면 8-E 에서 정의.

4. **테스트**: `pytest tests/` → 69 passed.

다음 단계: 8-E (맵 에디터).
