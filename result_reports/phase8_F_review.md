# Phase 8-F 코드 리뷰 — AI 학습 슬롯 (easy/medium/hard)

**신규/변경 파일**:
- `config/training.py` — `AI_SLOTS_DIR`, `AI_SLOTS` dict 추가
- `modes/ai_loader.py` (신규) — 슬롯 로더 + export
- `modes/train.py` — 학습 종료 시 `export_slots()` 자동 호출
- `tests/test_ai_loader.py` (신규, 8 케이스)
- `assets/ai/{easy,medium,hard}.zip` + `*_vecnormalize.pkl` (export 결과물)

**테스트**: 60 passed (기존 52 + 신규 8)

---

## A. 코드 흐름 / 의도

### Before
- 학습 산출물은 `ppo_racing_model.zip` (최종 만) + `vec_normalize.pkl` (1쌍)
- `competition` 이 이 1개 모델만 사용
- 학습 도중 50K step 마다 만들어지는 `checkpoints/*.zip` 은 단순 백업, 활용 X

### After
```
assets/ai/
  easy.zip                       (= ppo_racing_model_500000_steps.zip)
  easy_vecnormalize.pkl
  medium.zip                     (= 750000_steps)
  medium_vecnormalize.pkl
  hard.zip                       (= 1000000_steps)
  hard_vecnormalize.pkl
```

### API
```python
from modes.ai_loader import load_slot, export_slots, is_slot_available

# 슬롯 사용
model, normalize_fn = load_slot("easy")
norm_obs = normalize_fn(raw_obs)
action, _ = model.predict(norm_obs)

# 슬롯 export (학습 끝나면 train.py 가 자동, 사용자도 수동 호출 가능)
export_slots()
```

### 학습 종료 시 자동 export
`modes/train.py` 의 `train_ai()` 끝부분에 `export_slots()` 호출 추가.
TOTAL_TIMESTEPS=1,000,000 → CheckpointCallback 이 50K step 마다 저장 → 학습 끝에 500K/750K/1M 시점 zip 이 자동으로 슬롯 디렉토리에 복사됨.

---

## B. 코드 품질

### SOLID
- **SRP**: `ai_loader.py` 가 슬롯 I/O + load 전담. train.py / competition 은 호출만.
- **OCP**: 새 슬롯 (예: 200K=베이비, 1.5M=마스터) 추가 = `AI_SLOTS` dict 한 줄.
- **DIP**: 8-G 의 competition 이 구체 `MODEL_FILE` 대신 `load_slot()` 인터페이스에 의존하게 변경 예정.

### 예외 처리
- `KeyError`: 정의되지 않은 슬롯 이름 (`super-hard`).
- `FileNotFoundError`: 파일 둘 다 있어야 슬롯 가용 (`zip` 또는 `pkl` 한쪽만 → 누락 취급).
- `export_slots` 가 누락된 슬롯도 silently skip + 로그 — 학습이 중간에 끊겨도 일부 슬롯만 export 가능.

### 네이밍
- 슬롯 명: 사용자 시각 (`easy`/`medium`/`hard`) — 학습 step 수에 따른 의미 표현
- 함수: `load_slot`, `export_slots`, `is_slot_available` — 일관된 동사형

### 중복
- VecNormalize stats 로드 코드가 `competition._load_normalizer` 와 `ai_loader.load_slot` 양쪽에 존재.
- 8-G 에서 competition 이 `ai_loader.load_slot` 사용으로 통합 → 중복 제거 예정.

### 테스트 (신규 8)
- 경로 헬퍼 (zip/pkl 규약)
- `is_slot_available` — 미존재 / 한쪽만 존재 / 둘 다 존재
- `export_slots` — 실제 복사 + 누락 슬롯 처리 + 디렉토리 자동 생성
- `load_slot` — 알 수 없는 이름 / 파일 누락 시 예외
- 실제 슬롯 (assets/ai/easy.*) 가 있으면 predict smoke test

---

## C. Critical Path

### 학습 산출물 호환
- 기존 `ppo_racing_model.zip` 와 `vec_normalize.pkl` 그대로 유지 — competition 은 아직 이를 사용 (8-G 에서 슬롯 사용으로 전환).
- 슬롯 파일은 별도 추가물 — 기존 동작 영향 X.

### 데이터 정합성
- `shutil.copy2` 사용 → 원본 mtime 보존, 정확한 바이트 복사.
- VecNormalize stats 와 PPO zip 은 *학습 시점이 일치해야* 의미가 맞음. CheckpointCallback 의 `save_vecnormalize=True` 가 같은 step 에서 둘 다 저장 보장.

### 성능
- `load_slot` 호출 시 약 2-3초 (PPO + Dummy env init). competition 시작 시 한 번만.
- 6인전 (8-G) 에서 5 AI 로딩 = ~10-15초 시작 지연 예상 — 사용자에게 로딩 화면 필요 (8-G).

### 보안
- 외부 신뢰할 수 없는 zip 로드 시 PPO 의 pickle 안전성 이슈 가능. 본 프로젝트는 자기 학습 산출물만 → 문제 없음.

---

## D. 새 라이브러리 / 학습 포인트

- 신규 라이브러리 X. `shutil` 표준만.
- **PPO 학습 곡선 직관**: 500K step 은 보통 정책이 *어느 정도* 동작하지만 최적 X (코너링 미숙).
  750K 부터 안정, 1M 에서 수렴 — 6인전에서 "쉬운 적 vs 어려운 적" 의미 자연스럽게 분리.

---

## E. 리팩토링 / 개선 잔여

1. **`competition.py` 통합 (8-G)**: 현재 `_load_normalizer` 가 `ai_loader.load_slot` 와 중복. 8-G 에서 통합.
2. **슬롯 메타데이터**: 현재 슬롯 이름이 step 수만 표현. 성공률 / 평균 lap 시간 등 학습 통계 같이 저장하면 사용자 친화.
3. **버전 관리**: 슬롯이 obs space 변경 시 (예: cp_progress 추가) invalid. `ai_loader` 가 모델 metadata 검증 권장.

---

## F. 사용자 직접 작업 / 검토

1. **이미 export 됨**: 본 phase 시작 시 `python -c "from modes.ai_loader import export_slots; export_slots()"` 실행 완료. `assets/ai/` 에 6 파일 (3 zip + 3 pkl) 생성.

2. **확인 명령**:
   ```powershell
   Get-ChildItem assets/ai
   # easy.zip / easy_vecnormalize.pkl / medium.* / hard.*
   ```

3. **테스트**: `pytest tests/` → 60 passed.

4. **(선택) 다음 학습 자동 export 검증**: 다음 `python main.py` → AI 학습 끝나면 자동으로 `assets/ai/*` 가 새 값으로 덮어쓰임. 로그에 `[slots] easy ← ...` 확인.

다음 단계: 8-D (맵 시스템 — PNG + JSON 메타).
