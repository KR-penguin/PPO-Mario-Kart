# tests/test_map_loader.py
"""Phase 8-D: 맵 로더 (PNG + JSON 메타) 단위 테스트."""
import json
import os
import pytest
import pygame


@pytest.fixture
def tmp_tracks(tmp_path, monkeypatch):
    """임시 트랙 디렉토리. map_loader 의 TRACKS_DIR 를 monkeypatch."""
    d = tmp_path / "tracks"
    d.mkdir()
    monkeypatch.setattr("game.map_loader.TRACKS_DIR", str(d))
    return d


@pytest.fixture
def mini_png(tmp_tracks):
    """가장 작은 PNG 만들기 — 32×32 회색 도로."""
    surf = pygame.Surface((32, 32))
    surf.fill((195, 195, 195))
    path = tmp_tracks / "mini.png"
    pygame.image.save(surf, str(path))
    return path


def test_list_maps_empty(tmp_tracks):
    from game.map_loader import list_maps
    assert list_maps() == []


def test_list_maps_finds_pngs(tmp_tracks, mini_png):
    from game.map_loader import list_maps
    assert "mini" in list_maps()


def test_load_map_without_json_uses_defaults(tmp_tracks, mini_png):
    from game.map_loader import load_map
    md = load_map("mini")
    assert md.name == "mini"
    assert md.start_angle == 90.0
    assert md.checkpoint_order == []
    assert md.image_path.endswith("mini.png")


def test_load_map_with_json_uses_metadata(tmp_tracks, mini_png):
    from game.map_loader import load_map
    meta = {
        "name": "mini",
        "start_angle": 45.0,
        "checkpoint_order": [
            {"x": 10, "y": 20},
            {"x": 30, "y": 40},
        ],
    }
    (tmp_tracks / "mini.json").write_text(json.dumps(meta), encoding="utf-8")
    md = load_map("mini")
    assert md.start_angle == 45.0
    assert md.checkpoint_order == [(10.0, 20.0), (30.0, 40.0)]


def test_load_map_invalid_json_falls_back(tmp_tracks, mini_png):
    """JSON 깨졌으면 default 메타 + 경고."""
    from game.map_loader import load_map
    (tmp_tracks / "mini.json").write_text("not-json", encoding="utf-8")
    md = load_map("mini")
    assert md.start_angle == 90.0
    assert md.checkpoint_order == []


def test_load_map_missing_png_raises(tmp_tracks):
    from game.map_loader import load_map
    with pytest.raises(FileNotFoundError):
        load_map("does-not-exist")


def test_save_map_writes_both_files(tmp_tracks):
    """에디터(8-E) 가 호출할 save_map 검증."""
    from game.map_loader import save_map, MapData, map_paths
    surf = pygame.Surface((16, 16))
    surf.fill((255, 0, 0))
    md = MapData(
        name="new_map",
        image_path="",   # save_map 가 결정
        start_angle=180.0,
        checkpoint_order=[(5.0, 5.0)],
    )
    save_map(md, surf)
    png_path, json_path = map_paths("new_map")
    assert os.path.isfile(png_path)
    assert os.path.isfile(json_path)
    with open(json_path, "r", encoding="utf-8") as f:
        saved = json.load(f)
    assert saved["start_angle"] == 180.0
    assert saved["checkpoint_order"] == [{"x": 5.0, "y": 5.0}]


def test_track_auto_saves_json_when_missing(tmp_tracks, monkeypatch):
    """JSON 없는 트랙 첫 실행 시 자동으로 JSON 생성."""
    import json as _json
    # CP 픽셀 cluster 만들기 — 진회색 50px 이상
    surf = pygame.Surface((200, 200))
    surf.fill((195, 195, 195))   # 도로
    pygame.draw.circle(surf, (127, 127, 127), (50, 50), 10)
    pygame.draw.circle(surf, (127, 127, 127), (150, 50), 10)
    pygame.draw.circle(surf, (127, 127, 127), (100, 150), 10)
    png_path = tmp_tracks / "auto.png"
    pygame.image.save(surf, str(png_path))
    json_path = tmp_tracks / "auto.json"

    assert not json_path.exists()

    from game.track import Track
    t = Track(image_path=str(png_path))
    t.load()
    _ = t.checkpoints   # 첫 access → 자동 검출 + 저장

    assert json_path.exists(), "checkpoints 첫 호출 시 JSON 자동 생성돼야 함"
    meta = _json.loads(json_path.read_text(encoding="utf-8"))
    assert meta["name"] == "auto"
    assert meta["start_angle"] == 90.0
    assert len(meta["checkpoint_order"]) == 3


def test_track_does_not_overwrite_existing_json(tmp_tracks):
    """JSON 이 이미 있으면 자동 저장 skip — 사용자 편집 보존."""
    import json as _json
    surf = pygame.Surface((100, 100))
    surf.fill((195, 195, 195))
    pygame.draw.circle(surf, (127, 127, 127), (50, 50), 10)
    pygame.image.save(surf, str(tmp_tracks / "preserve.png"))

    json_path = tmp_tracks / "preserve.json"
    custom = {"name": "preserve", "start_angle": 45.0,
              "checkpoint_order": [{"x": 99, "y": 99}]}
    json_path.write_text(_json.dumps(custom), encoding="utf-8")

    from game.map_loader import load_map
    from game.track import Track
    md = load_map("preserve")
    t = Track(map_data=md)
    t.load()
    _ = t.checkpoints

    saved = _json.loads(json_path.read_text(encoding="utf-8"))
    assert saved["start_angle"] == 45.0, "기존 JSON 덮어쓰기 X"
    assert saved["checkpoint_order"] == [{"x": 99, "y": 99}]


def test_track_uses_map_data_checkpoint_order(tmp_tracks, mini_png):
    """Track 이 MapData.checkpoint_order 를 그대로 반환."""
    from game.track import Track
    from game.map_loader import load_map, MapData
    md = MapData(
        name="mini",
        image_path=str(mini_png),
        start_angle=90.0,
        checkpoint_order=[(1.0, 2.0), (3.0, 4.0), (5.0, 6.0)],
    )
    t = Track(map_data=md)
    t.load()
    cps = t.checkpoints
    assert cps == [(1.0, 2.0), (3.0, 4.0), (5.0, 6.0)]


def test_default_map_has_json():
    """assets/tracks/track.json 이 있으면 cp 좌표 검증 — 없으면 skip (사용자가 트랙 자유 추가/삭제 가능)."""
    import os
    from game.map_loader import load_map, map_paths
    png, _json = map_paths("track")
    if not os.path.isfile(png):
        pytest.skip("default 'track.png' 없음 (사용자가 트랙 정리)")
    md = load_map("track")
    assert len(md.checkpoint_order) == 3
    xs = [int(x) for x, _ in md.checkpoint_order]
    assert 1910 in xs
