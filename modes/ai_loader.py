# modes/ai_loader.py
"""AI 슬롯 로더 — 트랙별 × 난이도별 PPO 모델 + VecNormalize stats.

파일 규약:
  assets/ai/<map>_<slot>.zip
  assets/ai/<map>_<slot>_vecnormalize.pkl

  예: assets/ai/Rainbow Road_easy.zip
     assets/ai/Maple Treeway_hard_vecnormalize.pkl

학습 산출물 (checkpoints/) 도 트랙별로 분리되어야 fallback 가능:
  checkpoints/<MODEL_NAME>_<map>_<steps>_steps.zip
  checkpoints/<MODEL_NAME>_<map>_vecnormalize_<steps>_steps.pkl

train.py 가 CheckpointCallback 의 name_prefix 를 `<MODEL_NAME>_<map>` 으로
설정해야 위 패턴이 일치.

학습 끝나면 export_slots(map_name) 호출 → checkpoints/<...>_<map>_<...> 를
assets/ai/<map>_<slot>.{zip,pkl} 로 복사.
"""
import os
import re
import shutil
from typing import Callable, List, Optional, Tuple

import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize

from config.training import AI_SLOTS_DIR, AI_SLOTS, CHECKPOINT_DIR, MODEL_NAME
from game import RacingEnv


# CheckpointCallback save_freq 가 50k 정확 매치 안 됨 (N_ENVS=12 일 때 49,992 단위).
# 매칭 허용 오차 — n_envs 12 일 때 한 save_freq 간격이 ~50k 라 60k 까지는 안전.
SLOT_MATCH_TOLERANCE = 60_000


def checkpoint_name_prefix(map_name: str) -> str:
    """학습 CheckpointCallback 의 name_prefix. train.py 와 ai_loader 가 같은 식 사용."""
    return f"{MODEL_NAME}_{map_name}"


# -------- 파일 경로 --------
def slot_zip_path(map_name: str, slot: str) -> str:
    return os.path.join(AI_SLOTS_DIR, f"{map_name}_{slot}.zip")


def slot_vecnorm_path(map_name: str, slot: str) -> str:
    return os.path.join(AI_SLOTS_DIR, f"{map_name}_{slot}_vecnormalize.pkl")


def _checkpoint_paths(map_name: str, steps: int) -> Tuple[str, str]:
    """학습 중 CheckpointCallback 이 만드는 트랙별 체크포인트 경로."""
    prefix = checkpoint_name_prefix(map_name)
    zip_ = os.path.join(CHECKPOINT_DIR, f"{prefix}_{steps}_steps.zip")
    pkl  = os.path.join(CHECKPOINT_DIR, f"{prefix}_vecnormalize_{steps}_steps.pkl")
    return zip_, pkl


def _step_pattern_for_map(map_name: str) -> re.Pattern:
    """체크포인트 zip 파일명에서 step 추출 패턴 (트랙별)."""
    prefix = checkpoint_name_prefix(map_name)
    return re.compile(re.escape(prefix) + r"_(\d+)_steps\.zip$")


def _list_checkpoint_candidates(map_name: str, min_mtime: float = 0.0
                                ) -> List[Tuple[int, str, str]]:
    """checkpoints/ 안 (step, zip_path, pkl_path) 후보 — 트랙별 prefix 매칭만."""
    out = []
    if not os.path.isdir(CHECKPOINT_DIR):
        return out
    pattern = _step_pattern_for_map(map_name)
    prefix = checkpoint_name_prefix(map_name)
    for fn in os.listdir(CHECKPOINT_DIR):
        m = pattern.match(fn)
        if not m:
            continue
        zip_path = os.path.join(CHECKPOINT_DIR, fn)
        try:
            if os.path.getmtime(zip_path) < min_mtime:
                continue
        except OSError:
            continue
        step = int(m.group(1))
        pkl_path = os.path.join(
            CHECKPOINT_DIR, f"{prefix}_vecnormalize_{step}_steps.pkl"
        )
        if not os.path.isfile(pkl_path):
            continue
        out.append((step, zip_path, pkl_path))
    return out


def _closest_checkpoint(target: int, candidates: List[Tuple[int, str, str]]
                        ) -> Optional[Tuple[int, str, str]]:
    if not candidates:
        return None
    best = min(candidates, key=lambda c: abs(c[0] - target))
    if abs(best[0] - target) > SLOT_MATCH_TOLERANCE:
        return None
    return best


def export_slots(map_name: str, verbose: bool = True,
                 min_mtime: float = 0.0) -> dict:
    """checkpoints/ 에서 *이 트랙의* AI_SLOTS step zip 들을 assets/ai/ 로 복사."""
    os.makedirs(AI_SLOTS_DIR, exist_ok=True)
    candidates = _list_checkpoint_candidates(map_name, min_mtime=min_mtime)
    if verbose:
        print(f"[slots] {map_name}: 후보 zip {len(candidates)}개 (mtime>={min_mtime:.0f})")
    result = {}
    for slot, target in AI_SLOTS.items():
        best = _closest_checkpoint(target, candidates)
        if best is None:
            if verbose:
                print(f"[slots] {map_name}/{slot}: target {target:,} ±{SLOT_MATCH_TOLERANCE:,} 안 zip 없음")
            result[slot] = False
            continue
        actual, src_zip, src_pkl = best
        dst_zip = slot_zip_path(map_name, slot)
        dst_pkl = slot_vecnorm_path(map_name, slot)
        shutil.copy2(src_zip, dst_zip)
        shutil.copy2(src_pkl, dst_pkl)
        if verbose:
            tag = f"= {actual:,}" if actual == target else f"~ {actual:,} (target {target:,})"
            print(f"[slots] {map_name}/{slot} <- {os.path.basename(src_zip)} ({tag})")
        result[slot] = True
    return result


def _resolve_paths(map_name: str, slot: str) -> Tuple[str, str, str]:
    """슬롯 파일 우선, 없으면 checkpoints/ fallback."""
    sz = slot_zip_path(map_name, slot)
    sp = slot_vecnorm_path(map_name, slot)
    if os.path.isfile(sz) and os.path.isfile(sp):
        return sz, sp, "slot"
    if slot not in AI_SLOTS:
        return sz, sp, "missing"
    steps = AI_SLOTS[slot]
    cz, cp = _checkpoint_paths(map_name, steps)
    return cz, cp, "checkpoint"


def is_slot_available(map_name: str, slot: str) -> bool:
    """그 트랙의 슬롯 (또는 fallback checkpoint) 가 둘 다 존재하면 True."""
    if slot not in AI_SLOTS:
        return False
    z, p, _ = _resolve_paths(map_name, slot)
    return os.path.isfile(z) and os.path.isfile(p)


def load_slot(map_name: str, slot: str) -> Tuple[PPO, Callable[[np.ndarray], np.ndarray]]:
    """그 트랙의 슬롯 모델 로드 — (PPO, normalize_fn)."""
    if slot not in AI_SLOTS:
        raise KeyError(f"알 수 없는 슬롯 '{slot}'. 가용: {list(AI_SLOTS)}")
    z, p, source = _resolve_paths(map_name, slot)
    if not (os.path.isfile(z) and os.path.isfile(p)):
        raise FileNotFoundError(
            f"슬롯 '{map_name}/{slot}' 파일 누락. {z} 또는 {p} 가 없습니다. "
            f"먼저 'python train.py' 로 '{map_name}' 학습 후 export."
        )
    if source == "checkpoint":
        print(f"[ai_loader] {map_name}/{slot}: checkpoints/ 직접 사용 (export 안 됨)")

    dummy = DummyVecEnv([lambda: RacingEnv()])
    vn = VecNormalize.load(p, dummy)
    vn.training = False
    rms = vn.obs_rms
    clip = float(vn.clip_obs)
    eps = float(vn.epsilon)

    def normalize(obs: np.ndarray) -> np.ndarray:
        return np.clip(
            (obs - rms.mean) / np.sqrt(rms.var + eps),
            -clip, clip,
        ).astype(np.float32)

    model = PPO.load(z)
    return model, normalize
