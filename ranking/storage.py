# ranking/storage.py
"""Solo 모드 기록의 SQLite 저장소.

스키마:
  solo_records
    id              INTEGER PK
    nickname        TEXT
    map_name        TEXT NOT NULL DEFAULT 'track'   -- 트랙별 분리 (Phase 8 이후)
    total_frames    INTEGER   -- 전체 lap 총 frame (UI 표시는 deprecated)
    best_lap_frames INTEGER   -- 가장 빠른 lap
    avg_lap_frames  REAL      -- lap 평균
    created_at      TIMESTAMP

기존 스키마(map_name 없는 DB)도 자동 마이그레이션 — 컬럼 추가.
"""
import os
import sqlite3
from typing import List, Tuple

DEFAULT_DB_PATH = "ranking.db"
LEGACY_MAP_NAME = "track"   # map_name 컬럼 추가 전 기록은 기본 트랙으로 간주


class RankingDB:
    def __init__(self, path: str = DEFAULT_DB_PATH):
        self.path = path
        self._init_schema()

    def _connect(self):
        return sqlite3.connect(self.path)

    def _init_schema(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS solo_records (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    nickname        TEXT NOT NULL,
                    map_name        TEXT NOT NULL DEFAULT 'track',
                    total_frames    INTEGER NOT NULL,
                    best_lap_frames INTEGER NOT NULL,
                    avg_lap_frames  REAL NOT NULL,
                    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # 기존 DB 에 map_name 컬럼이 없으면 추가 (마이그레이션)
            cols = [r[1] for r in conn.execute("PRAGMA table_info(solo_records)").fetchall()]
            if "map_name" not in cols:
                print(f"[ranking] 기존 DB 마이그레이션: map_name 컬럼 추가 (default='{LEGACY_MAP_NAME}')")
                conn.execute(
                    f"ALTER TABLE solo_records ADD COLUMN map_name TEXT NOT NULL DEFAULT '{LEGACY_MAP_NAME}'"
                )
            # 인덱스
            conn.execute("CREATE INDEX IF NOT EXISTS idx_map_best "
                         "ON solo_records(map_name, best_lap_frames)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_map_avg "
                         "ON solo_records(map_name, avg_lap_frames)")

    def insert(self, nickname: str, total_frames: int,
               best_lap_frames: int, avg_lap_frames: float,
               map_name: str = LEGACY_MAP_NAME) -> int:
        """새 기록 저장. 삽입된 id 반환."""
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO solo_records "
                "(nickname, map_name, total_frames, best_lap_frames, avg_lap_frames) "
                "VALUES (?, ?, ?, ?, ?)",
                (nickname, map_name,
                 int(total_frames), int(best_lap_frames), float(avg_lap_frames)),
            )
            return int(cur.lastrowid)

    def top(self, n: int = 20, sort_by: str = "best",
            map_name: str | None = None) -> List[Tuple]:
        """상위 N 기록. sort_by: 'total' | 'best' | 'avg'.
        map_name 지정 시 그 트랙 기록만, None 이면 전체.

        반환: (nickname, total_frames, best_lap_frames, avg_lap_frames, created_at, map_name)
        """
        column = {
            "total": "total_frames",
            "best":  "best_lap_frames",
            "avg":   "avg_lap_frames",
        }.get(sort_by, "best_lap_frames")
        with self._connect() as conn:
            if map_name is None:
                cur = conn.execute(
                    f"SELECT nickname, total_frames, best_lap_frames, avg_lap_frames, "
                    f"created_at, map_name FROM solo_records "
                    f"ORDER BY {column} ASC LIMIT ?",
                    (n,),
                )
            else:
                cur = conn.execute(
                    f"SELECT nickname, total_frames, best_lap_frames, avg_lap_frames, "
                    f"created_at, map_name FROM solo_records "
                    f"WHERE map_name = ? ORDER BY {column} ASC LIMIT ?",
                    (map_name, n),
                )
            return cur.fetchall()

    def player_rank(self, record_id: int, sort_by: str = "best",
                    map_name: str | None = None) -> int | None:
        """방금 저장한 record 의 sort_by 기준 순위 (1-based). 없으면 None.
        map_name 지정 시 그 트랙 안에서의 순위 — None 이면 record 의 map 으로 자동 사용.
        """
        column = {
            "total": "total_frames",
            "best":  "best_lap_frames",
            "avg":   "avg_lap_frames",
        }.get(sort_by, "best_lap_frames")
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT {column}, map_name FROM solo_records WHERE id = ?",
                (record_id,),
            ).fetchone()
            if row is None:
                return None
            value, rec_map = row
            target_map = map_name if map_name is not None else rec_map
            count = conn.execute(
                f"SELECT COUNT(*) FROM solo_records "
                f"WHERE map_name = ? AND {column} < ?",
                (target_map, value),
            ).fetchone()[0]
            return int(count) + 1

    def list_maps(self) -> List[str]:
        """기록이 존재하는 트랙 이름들."""
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT DISTINCT map_name FROM solo_records ORDER BY map_name ASC"
            )
            return [r[0] for r in cur.fetchall()]
