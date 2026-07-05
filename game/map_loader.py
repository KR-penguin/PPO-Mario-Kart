# game/map_loader.py
"""맵 데이터 (PNG + JSON 메타) 로드 / 저장.

포맷:
  assets/tracks/<name>.png   — 픽셀 색 규약 (회색=도로, 검정=벽, 진회색=CP, 초록=골)
  assets/tracks/<name>.json  — 메타데이터:
    {
      "name": "default",
      "start_angle": 90.0,
      "checkpoint_order": [
        {"x": 1910, "y": 781},   # 0번 (가장 먼저 통과해야 할 CP)
        {"x": 4568, "y": 1434},  # 1번
        {"x": 2310, "y": 2398}   # 2번
      ]
    }

JSON 이 없으면 자동 검출 (Track 의 픽셀 스캔 순서) 로 fallback — 기존 트랙 그대로 동작.
JSON 의 `checkpoint_order` 가 ground truth → CP 통과 순서가 사용자 의도와 일치.
"""
import json
import os
from dataclasses import dataclass, field
from typing import List, Tuple


TRACKS_DIR = "assets/tracks"
DEFAULT_MAP_NAME = "track"   # assets/tracks/track.png + (옵션) track.json


@dataclass
class MapData:
    name: str
    image_path: str
    start_angle: float = 90.0
    # 사용자가 정의한 CP 통과 순서. 비어 있으면 Track 의 픽셀 검출 순서 사용.
    checkpoint_order: List[Tuple[float, float]] = field(default_factory=list)
    # 트랙 난이도 — 맵 선택 UI 의 표시용. easy / medium / hard. JSON 없으면 medium.
    difficulty: str = "medium"


def map_paths(name: str) -> Tuple[str, str]:
    return (
        os.path.join(TRACKS_DIR, f"{name}.png"),
        os.path.join(TRACKS_DIR, f"{name}.json"),
    )


def list_maps() -> list:
    """assets/tracks/ 안 *.png 파일들의 이름 (확장자 제외)."""
    if not os.path.isdir(TRACKS_DIR):
        return []
    names = [
        f[:-4] for f in os.listdir(TRACKS_DIR)
        if f.lower().endswith(".png")
    ]
    return sorted(names)


def load_map(name: str) -> MapData:
    """맵 데이터 로드. PNG 없으면 FileNotFoundError, JSON 없으면 default 메타 사용."""
    png_path, json_path = map_paths(name)
    if not os.path.isfile(png_path):
        raise FileNotFoundError(f"맵 PNG 없음: {png_path}")

    start_angle = 90.0
    cp_order: List[Tuple[float, float]] = []
    difficulty = "medium"
    if os.path.isfile(json_path):
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            start_angle = float(meta.get("start_angle", 90.0))
            for pt in meta.get("checkpoint_order", []):
                cp_order.append((float(pt["x"]), float(pt["y"])))
            difficulty = str(meta.get("difficulty", "medium")).lower()
            if difficulty not in ("easy", "medium", "hard"):
                difficulty = "medium"
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            print(f"[map_loader] {json_path} 파싱 실패 → default 메타: {e}")

    return MapData(
        name=name,
        image_path=png_path,
        start_angle=start_angle,
        checkpoint_order=cp_order,
        difficulty=difficulty,
    )


def save_map(map_data: MapData, surface) -> None:
    """맵 에디터(8-E) 가 호출. PNG + JSON 동시 저장.
    surface: pygame.Surface — 에디터 캔버스. 별도 import 회피.
    """
    import pygame  # lazy
    png_path, json_path = map_paths(map_data.name)
    os.makedirs(TRACKS_DIR, exist_ok=True)
    pygame.image.save(surface, png_path)
    meta = {
        "name": map_data.name,
        "start_angle": map_data.start_angle,
        "difficulty": map_data.difficulty,
        "checkpoint_order": [
            {"x": float(x), "y": float(y)} for x, y in map_data.checkpoint_order
        ],
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print(f"[map_loader] 저장 — {png_path}, {json_path}")
