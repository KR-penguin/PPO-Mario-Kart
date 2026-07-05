# Phase 9 코드 리뷰 — 웹 전환 (pygbag 인프라)

**신규 파일**:
- `main_web.py` — pygbag 진입점 (asyncio + 비활성 모드 안내)
- `requirements_web.txt` — pygame + numpy 만 (torch / sb3 / gymnasium 제외)
- `web/README.md` — 빌드/배포 가이드
- `tools/__init__.py`, `tools/export_onnx.py` — VecNormalize stats JSON export + ONNX 변환 skeleton
- `tests/test_web_build.py` (신규, 6 케이스)

**테스트**: 90 passed (기존 84 + 신규 6)

---

## A. 코드 흐름 / 의도

### 본 phase 의 범위
- "**웹 빌드 인프라 준비**" — 실제 deployment 는 사용자 검증 후 후속 작업.
- 핵심: pygbag 가 transpile 할 수 있는 진입점 + 비활성 모드 정책 + 의존성 분리.

### main_web.py
```python
async def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED)
    device = HybridInput()
    while True:
        choice = run_main_menu(screen, clock, device)
        if choice in WEB_DISABLED_MODES:
            await _show_message(screen, clock, "데스크톱 전용입니다.")
            continue
        fn = DISPATCH.get(choice)
        fn(screen, clock, device)
        await asyncio.sleep(0)   # pygbag yield

asyncio.run(main())
```

### 비활성 모드
- **train**: SubprocVecEnv (multiprocessing) WASM 미지원
- **competition**: torch / sb3 의존
- **test**: 동일
- **ranking**: SQLite 미지원 (향후 localStorage 마이그레이션)

### tools/export_onnx.py
- `export_normalize_stats(slot_name)`: VecNormalize 의 mean/var/clip/epsilon → JSON.
  - 웹 측에서 raw obs 정규화 재현용. **이 부분은 작동.**
- `export_policy(slot_name)`: PPO policy → ONNX. **skeleton** — `NotImplementedError`.
  - 후속 작업: torch.onnx.export + sb3 policy.forward trace.

### requirements_web.txt
```
pygame>=2.5
numpy>=1.24
```
- pygbag 가 이 두 가지만 WASM 으로 처리 가능.
- torch / sb3 / tensorboard 제외 → 빌드 가능성 보장.

---

## B. 코드 품질

### SOLID
- **SRP**: `main_web` 진입점 만. UI/모드/렌더는 기존 모듈 그대로 (이전 phase 의 분리 효과).
- **OCP**: `WEB_DISABLED_MODES` set 확장 = 코드 변경 X.

### 비활성 모드 처리
- early return + 안내 메시지 → 사용자가 어떤 기능이 안 되는지 즉시 알 수 있음.
- 묵시적 실패 (예: import 에러로 crash) X.

### 네이밍
- `WEB_DISABLED_MODES` (set 상수) — 명시적 의도.
- `main_web.py` vs `main.py` — 진입점 분리 명확.

### 의존성 분리
- `requirements.txt`: 데스크톱 (torch, sb3, gymnasium, tensorboard, pygame, numpy)
- `requirements_web.txt`: 웹 (pygame, numpy 만)
- 두 파일이 분리됐다는 자체가 의도.

### 테스트 (신규 6)
- `main_web` import OK (torch / sb3 직접 import X — lazy import 로 webdest 분리)
- `WEB_DISABLED_MODES` set 에 핵심 모드 포함
- `requirements_web.txt` 에 torch / sb3 / gymnasium 미포함, pygame / numpy 포함
- `web/README.md` 존재 + pygbag/main_web.py 언급
- `export_onnx.export_policy` 가 `NotImplementedError` (skeleton 명시)
- `export_normalize_stats` 실제 동작 (slot 가용 시 JSON 생성, mean/var 14 차원 확인)

---

## C. Critical Path

### 빌드 검증 미수행 ⚠
- 본 phase 에서는 `python -m pygbag main_web.py` 를 실행해보지 않음 (pygbag 미설치).
- 따라서 진짜 transpile 성공 여부는 사용자 검증 필요.
- 예상 문제:
  - 한글 폰트 OTF 파일이 pygbag 빌드에 포함될지 (font 폴더 emit)
  - `tools/` 의 sb3 import 가 transpile 중 fail 할 수 있음 → tools 패키지를 web 빌드에 포함 안 하면 됨 (pygbag 가 자동 트리 추적)

### 모드 함수 async 미변환
- 기존 `play_solo`, `run_main_menu` 등이 sync `while True` loop.
- pygbag 는 `await asyncio.sleep(0)` 없으면 브라우저가 freeze 가능.
- **현재 상태**: main_web 가 외부에서 await 호출만 (모드 종료 후) — 모드 안 frame 들은 yield X.
- 임시 회피: 짧은 게임 모드 (솔로) 는 사용자가 ESC 로 중단 가능. 진짜 production 수준은 Phase 9 follow-up.

### 데이터 마이그레이션 (미완)
- `ranking.db` (SQLite) → localStorage (각 사용자 브라우저).
- `assets/tracks/*.png+json` 저장 → 브라우저 file API 또는 IndexedDB.
- 현재는 학습된 모델만 read-only 가정.

### 보안
- pygbag 빌드 결과는 client-side 코드. 학습된 모델 zip 도 다운로드 됨 — 모델 자체 공개 OK 라면 문제 X.

---

## D. 새 라이브러리 / 학습 포인트

- **pygbag**: pygame → WebAssembly transpiler. 의존성 트리 자동 패키징.
- **asyncio**: Python 의 표준 비동기 라이브러리. `await asyncio.sleep(0)` = yield to event loop.
- **onnxruntime-web** (향후): ONNX 모델의 WASM 추론. `torch` 없이도 학습된 policy 실행.

---

## E. 리팩토링 / 개선 잔여 (Phase 9 follow-up)

1. **async 변환**: `play_solo` / `run_main_menu` 등 모든 모드 함수의 frame loop 에 `await asyncio.sleep(0)` 추가. 변경 폭 크지만 mechanical.
2. **PPO → ONNX export 완성**: `tools/export_onnx.py:export_policy` 구현.
3. **localStorage ranking**: SQLite 의존 제거, `pygame.persist` 또는 직접 `js.localStorage` 호출.
4. **빌드 자동화**: GitHub Actions 로 main → gh-pages 자동 배포.
5. **모바일 UX**: 가상 조이스틱 (터치) 컨트롤 추가.

---

## F. 사용자 직접 작업 / 검토

### 빌드 시도
```powershell
pip install pygbag
python -m pygbag main_web.py
# build/web/ 생성. http://localhost:8000 자동 오픈.
```

### 동작 확인 (브라우저)
- 메인 메뉴 → 솔로 / 차 선택 / 맵 선택 / 맵 에디터 정상 동작
- 학습 / 경쟁 / AI 주행 / 랭킹 → "데스크톱 전용" 안내 후 메뉴 복귀

### 알려진 문제 가능성
- 한글 폰트 (VITRO CORE OTF) 가 WASM 빌드에 포함되는지 확인
- assets/ai/*.zip 이 빌드 안에 들어가긴 하지만 사용 X (메모리 낭비) — 향후 web 빌드 시 제외

### 테스트
```powershell
pytest tests/
# 90 passed
```

---

## Phase 8 + 9 종합

| Phase | 핵심 변경 | LOC 추가 | 테스트 수 |
|-------|----------|----------|----------|
| 8-A | CP 순서 검증 | ~30 | 8 |
| 8-B | 트로피 이미지 | ~30 | 5 |
| 8-C | 차 선택 + session.py | ~100 | 7 |
| 8-H | Multiprocessing scale | ~50 | 5 |
| 8-F | AI 슬롯 (easy/med/hard) | ~80 | 8 |
| 8-D | 맵 시스템 (PNG+JSON) | ~200 | 9 |
| 8-E | 맵 에디터 | ~280 | 9 |
| 8-G | 6인전 competition | ~250 | 6 |
| 9   | 웹 빌드 인프라 | ~150 | 6 |
| **합** | | **~1170** | **63 신규 (90 총)** |

다음 단계: Phase 9 후속 (실제 pygbag 빌드 검증 + async 변환).
