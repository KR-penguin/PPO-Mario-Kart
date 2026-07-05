# tests/test_web_build.py
"""Phase 9: 웹 빌드용 main_web.py / requirements_web.txt 점검."""
import os
import pytest


def test_main_web_imports():
    """main_web 모듈이 정상 import (no torch/sb3 의존 직접 import)."""
    import main_web
    assert hasattr(main_web, "main")
    assert hasattr(main_web, "WEB_DISABLED_MODES")


def test_web_disabled_modes_contains_ai_modes():
    """torch 의존 모드들이 비활성 set 에 포함."""
    from main_web import WEB_DISABLED_MODES
    for required in ("train", "competition", "test"):
        assert required in WEB_DISABLED_MODES


def test_requirements_web_excludes_torch():
    """requirements_web.txt 가 torch / stable-baselines3 / gymnasium 미포함."""
    with open("requirements_web.txt", "r", encoding="utf-8") as f:
        content = f.read().lower()
    assert "torch" not in content
    assert "stable-baselines3" not in content
    assert "gymnasium" not in content
    # 필수는 포함
    assert "pygame" in content
    assert "numpy" in content


def test_web_readme_exists():
    """배포 가이드 문서 존재."""
    assert os.path.isfile("web/README.md")
    with open("web/README.md", "r", encoding="utf-8") as f:
        content = f.read()
    assert "pygbag" in content
    assert "main_web.py" in content


def test_export_onnx_skeleton_raises():
    """tools/export_onnx.py: ONNX 변환은 skeleton — NotImplementedError."""
    from tools.export_onnx import export_policy
    with pytest.raises(NotImplementedError):
        export_policy("easy")


def test_export_normalize_stats_creates_json(tmp_path):
    """VecNormalize stats → JSON export (트랙×슬롯). 환경 의존 — 슬롯 없으면 skip."""
    from game.map_loader import list_maps
    from modes.ai_loader import is_slot_available
    maps = list_maps()
    candidate = None
    for m in maps:
        if is_slot_available(m, "easy"):
            candidate = m
            break
    if candidate is None:
        pytest.skip("어떤 맵에도 easy 슬롯 없음")
    from tools.export_onnx import export_normalize_stats
    try:
        out = export_normalize_stats(candidate, "easy", out_dir=str(tmp_path))
    except FileNotFoundError as e:
        pytest.skip(f"환경 의존: {e}")
    assert os.path.isfile(out)
    import json
    with open(out, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert "mean" in data
    assert "var" in data
    assert "clip_obs" in data
    assert "epsilon" in data
    # obs shape 14
    assert len(data["mean"]) == 14
