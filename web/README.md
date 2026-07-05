# 웹 빌드 가이드 (Phase 9)

## TL;DR

```powershell
pip install pygbag
python -m pygbag main_web.py
```

→ `build/web/` 에 정적 파일 생성. `index.html` 을 브라우저에 띄우면 게임 동작.

---

## 1. 동작 / 비활성 모드

| 모드 | 데스크톱 | 웹 (Phase 9) | 비고 |
|------|----------|--------------|------|
| 솔로 주행 | ✅ | ✅ | |
| 차 선택 | ✅ | ✅ | |
| 맵 선택 | ✅ | ✅ | |
| 맵 에디터 | ✅ | ⚠ | 저장은 브라우저 IndexedDB 필요 (향후) |
| 경쟁 (6인전) | ✅ | ❌ | torch 의존 — Phase 9 follow-up |
| AI 학습 | ✅ | ❌ | multiprocessing 미지원 |
| AI 주행 | ✅ | ❌ | PPO 추론 미지원 |
| 랭킹 | ✅ | ❌ | SQLite 미지원 — localStorage 마이그레이션 필요 |

비활성 모드 선택 시 "데스크톱 전용입니다" 안내 후 메뉴 복귀.

---

## 2. 빌드 환경

### 의존성
```
pip install pygbag
pip install -r requirements_web.txt   # pygame + numpy
```

### 빌드 명령
```powershell
python -m pygbag main_web.py
```
- pygbag 가 `main_web.py` 와 import 트리를 WASM 으로 transpile.
- 출력: `build/web/{index.html, assets/, main_web.wasm.zip}`.
- 로컬 테스트: `python -m pygbag --port 8000 main_web.py` 후 `http://localhost:8000`.

---

## 3. 호스팅

### GitHub Pages (가장 단순)
```powershell
cd build/web
git init && git add -A && git commit -m "build"
git push origin gh-pages
```
→ `https://<user>.github.io/<repo>/`.

### 다른 정적 호스팅
- Netlify / Vercel / Cloudflare Pages — drop & deploy
- `build/web/` 디렉토리만 publish

---

## 4. Phase 9 의 범위 / 한계

본 phase 는 **빌드 인프라 준비** 만:
- `main_web.py` — asyncio 진입점 (pygbag 호환)
- `requirements_web.txt` — 경량 의존성
- 비활성 모드 안내

**실제 pygbag 빌드 / 배포는 사용자 검증 후 추가 작업**. 본 phase 는 빌드 가능성 + 동작 모드를 명시.

---

## 5. 향후 (Phase 9 후속)

1. **모드 함수 async 변환**: `play_solo`, `run_main_menu` 등이 frame 마다 `await asyncio.sleep(0)` 호출. 현재는 sync 라 브라우저 freeze 가능.

2. **PPO → ONNX export**: `tools/export_onnx.py` 스켈레톤 작성. 웹에서 onnxruntime-web 으로 6인전 동작.

3. **저장소 마이그레이션**:
   - `ranking.db` (SQLite) → localStorage 또는 IndexedDB
   - 맵 저장 (`assets/tracks/*.{png,json}`) → IndexedDB blob + JSON

4. **컨트롤러 호환**: 일부 브라우저가 Gamepad API 미지원 → 키보드 fallback 강제.

5. **dev server**: `pygbag --port 8000 main_web.py` 로 hot reload.

---

## 6. 알려진 이슈

- **첫 로드 느림**: pygame WASM + assets 다운로드 (~5-10 MB) — 1~3초.
- **모바일 키보드**: 솔로 모드의 닉네임 입력 (`run_nickname_input`) 의 OSK 는 모바일 화면에서 작음.
- **fullscreen**: pygbag 가 fullscreen 시도 시 일부 브라우저 차단 → SCALED 만 사용.
