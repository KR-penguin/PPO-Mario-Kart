# tests/test_ai_loader.py
"""AI 슬롯 로더 — 트랙별 × 난이도별 파일 매핑 검증."""
import os
import pytest


@pytest.fixture
def tmp_slots(tmp_path, monkeypatch):
    slot_dir = tmp_path / "ai_slots"
    ckpt_dir = tmp_path / "checkpoints"
    slot_dir.mkdir()
    ckpt_dir.mkdir()
    monkeypatch.setattr("modes.ai_loader.AI_SLOTS_DIR", str(slot_dir))
    monkeypatch.setattr("modes.ai_loader.CHECKPOINT_DIR", str(ckpt_dir))
    return slot_dir, ckpt_dir


def test_slot_path_includes_map_name(tmp_slots):
    """파일명 규약: <map>_<slot>.zip."""
    from modes.ai_loader import slot_zip_path, slot_vecnorm_path
    slot_dir, _ = tmp_slots
    assert slot_zip_path("Rainbow Road", "easy") == os.path.join(str(slot_dir),
                                                                  "Rainbow Road_easy.zip")
    assert slot_vecnorm_path("Maple Treeway", "hard") == os.path.join(
        str(slot_dir), "Maple Treeway_hard_vecnormalize.pkl")


def test_checkpoint_name_prefix_per_map():
    """학습 체크포인트도 트랙별 prefix — 다른 트랙 학습이 안 겹치게."""
    from modes.ai_loader import checkpoint_name_prefix
    from config.training import MODEL_NAME
    assert checkpoint_name_prefix("Rainbow Road") == f"{MODEL_NAME}_Rainbow Road"


def test_is_slot_available_false_when_missing(tmp_slots):
    from modes.ai_loader import is_slot_available
    assert is_slot_available("Rainbow Road", "easy") is False


def test_is_slot_available_true_with_files(tmp_slots):
    from modes.ai_loader import is_slot_available, slot_zip_path, slot_vecnorm_path
    open(slot_zip_path("track", "easy"), "wb").close()
    open(slot_vecnorm_path("track", "easy"), "wb").close()
    assert is_slot_available("track", "easy") is True


def test_different_maps_isolated(tmp_slots):
    """한 트랙 슬롯이 있어도 다른 트랙은 별도."""
    from modes.ai_loader import is_slot_available, slot_zip_path, slot_vecnorm_path
    open(slot_zip_path("track_a", "easy"), "wb").close()
    open(slot_vecnorm_path("track_a", "easy"), "wb").close()
    assert is_slot_available("track_a", "easy") is True
    assert is_slot_available("track_b", "easy") is False


def test_export_slots_uses_map_specific_checkpoints(tmp_slots):
    """export_slots 가 그 트랙의 checkpoints 만 복사."""
    from modes.ai_loader import (
        export_slots, slot_zip_path, slot_vecnorm_path, checkpoint_name_prefix,
    )
    from config.training import AI_SLOTS
    _, ckpt_dir = tmp_slots

    # 트랙 A 의 easy step 파일만 준비
    map_a = "track_a"
    steps = AI_SLOTS["easy"]
    prefix = checkpoint_name_prefix(map_a)
    (ckpt_dir / f"{prefix}_{steps}_steps.zip").write_bytes(b"a")
    (ckpt_dir / f"{prefix}_vecnormalize_{steps}_steps.pkl").write_bytes(b"a")

    # 다른 트랙 'track_b' 의 같은 step 파일도 따로
    map_b = "track_b"
    prefix_b = checkpoint_name_prefix(map_b)
    (ckpt_dir / f"{prefix_b}_{steps}_steps.zip").write_bytes(b"b")
    (ckpt_dir / f"{prefix_b}_vecnormalize_{steps}_steps.pkl").write_bytes(b"b")

    r_a = export_slots(map_name=map_a, verbose=False)
    r_b = export_slots(map_name=map_b, verbose=False)
    assert r_a["easy"] is True
    assert r_b["easy"] is True

    # 복사된 파일이 각 트랙의 zip 내용을 따로
    with open(slot_zip_path(map_a, "easy"), "rb") as f:
        assert f.read() == b"a"
    with open(slot_zip_path(map_b, "easy"), "rb") as f:
        assert f.read() == b"b"


def test_load_slot_raises_when_unknown_slot(tmp_slots):
    from modes.ai_loader import load_slot
    with pytest.raises(KeyError):
        load_slot("any-map", "super-hard")


def test_load_slot_raises_when_missing_files(tmp_slots):
    from modes.ai_loader import load_slot
    with pytest.raises(FileNotFoundError):
        load_slot("any-map", "easy")
