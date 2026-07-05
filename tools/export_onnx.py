# tools/export_onnx.py
"""PPO policy → ONNX export — 웹 추론 (onnxruntime-web) 준비.

sb3 가 직접 ONNX export API 제공 안 함. 직접 policy.forward 를 trace.

진행 상태: SKELETON (Phase 9 의 follow-up 작업).
완성되면:
  python -m tools.export_onnx easy
    → assets/ai/easy.onnx 생성

웹 측: onnxruntime-web 로 .onnx 로드 후 obs 정규화 + forward → action.
VecNormalize stats 도 JSON 으로 별도 export 필요.
"""
import os
import sys

import numpy as np


def export_policy(slot_name: str, out_dir: str = "assets/ai") -> str:
    """PPO policy 를 ONNX 로 변환.
    Returns: 출력 파일 경로.
    Raises:  NotImplementedError — 본 phase 9 범위 밖.
    """
    raise NotImplementedError(
        "PPO → ONNX export 는 Phase 9 후속 작업입니다. "
        "현재는 main_web.py 가 학습/AI 모드 비활성으로 처리."
    )


def export_normalize_stats(map_name: str, slot_name: str,
                            out_dir: str = "assets/ai") -> str:
    """VecNormalize stats 를 JSON 으로 변환 (트랙×슬롯)."""
    from modes.ai_loader import slot_vecnorm_path
    from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize
    from game import RacingEnv

    pkl_path = slot_vecnorm_path(map_name, slot_name)
    if not os.path.isfile(pkl_path):
        raise FileNotFoundError(f"슬롯 stats 없음: {pkl_path}")

    dummy = DummyVecEnv([lambda: RacingEnv()])
    vn = VecNormalize.load(pkl_path, dummy)
    rms = vn.obs_rms
    stats = {
        "mean": rms.mean.tolist(),
        "var": rms.var.tolist(),
        "clip_obs": float(vn.clip_obs),
        "epsilon": float(vn.epsilon),
    }
    import json
    out_path = os.path.join(out_dir, f"{map_name}_{slot_name}_stats.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(f"[onnx] stats → {out_path}")
    return out_path


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: python -m tools.export_onnx <map_name> <slot_name>")
        sys.exit(1)
    export_normalize_stats(sys.argv[1], sys.argv[2])
