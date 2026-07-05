# tests/test_ranking_db.py
"""RankingDB 트랙별 분리 + 마이그레이션 검증."""
import os
import sqlite3
import pytest

from ranking import RankingDB
from ranking.storage import LEGACY_MAP_NAME


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test_ranking.db"
    return RankingDB(str(path))


def test_insert_with_map_name(db):
    rid = db.insert("alice", 5000, 1100, 1200.0, map_name="track2")
    rows = db.top(n=10, sort_by="best", map_name="track2")
    assert len(rows) == 1
    nickname, total, best, avg, _created, mp = rows[0]
    assert nickname == "alice"
    assert mp == "track2"


def test_top_filters_by_map(db):
    db.insert("a", 5000, 1100, 1200.0, map_name="track")
    db.insert("b", 5000, 1000, 1100.0, map_name="track2")
    db.insert("c", 5000, 1050, 1150.0, map_name="track")

    on_track = db.top(n=10, sort_by="best", map_name="track")
    on_track2 = db.top(n=10, sort_by="best", map_name="track2")
    assert len(on_track) == 2
    assert len(on_track2) == 1
    assert {r[0] for r in on_track} == {"a", "c"}
    assert {r[0] for r in on_track2} == {"b"}


def test_top_no_filter_returns_all(db):
    db.insert("a", 5000, 1000, 1100.0, map_name="track")
    db.insert("b", 5000, 1100, 1200.0, map_name="track2")
    rows = db.top(n=10, sort_by="best", map_name=None)
    assert len(rows) == 2


def test_player_rank_per_track(db):
    """같은 시간 기록도 다른 트랙이면 별도 순위."""
    db.insert("a", 5000, 1000, 1100.0, map_name="track")
    db.insert("b", 5000, 1100, 1200.0, map_name="track")
    c_id = db.insert("c", 5000, 1050, 1150.0, map_name="track")
    # track2 에서는 c 보다 빠른 기록
    db.insert("z", 5000, 900, 1000.0, map_name="track2")

    rank_in_track = db.player_rank(c_id, sort_by="best", map_name="track")
    assert rank_in_track == 2   # a (1000) < c (1050) < b (1100)

    # track2 안에서는 c 가 더 빠른 기록 (1050) 보다 빠른 게 없음 (track2 에 c 없음)
    rank_default = db.player_rank(c_id, sort_by="best")
    assert rank_default == 2   # record 의 map (track) 자동 사용


def test_list_maps(db):
    db.insert("a", 5000, 1000, 1100.0, map_name="track")
    db.insert("b", 5000, 1100, 1200.0, map_name="track2")
    db.insert("c", 5000, 1200, 1300.0, map_name="track")
    maps = db.list_maps()
    assert maps == ["track", "track2"]


def test_default_map_name(db):
    """map_name 미지정 시 LEGACY_MAP_NAME 사용 (기존 호환)."""
    db.insert("alice", 5000, 1000, 1100.0)
    rows = db.top(n=10, sort_by="best", map_name=LEGACY_MAP_NAME)
    assert len(rows) == 1


def test_migration_adds_map_name_column(tmp_path):
    """기존 (map_name 없는) DB 가 있어도 init 시 컬럼 추가."""
    db_path = tmp_path / "legacy.db"
    # 옛 스키마 그대로 만들기
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute("""
            CREATE TABLE solo_records (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                nickname        TEXT NOT NULL,
                total_frames    INTEGER NOT NULL,
                best_lap_frames INTEGER NOT NULL,
                avg_lap_frames  REAL NOT NULL,
                created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute(
            "INSERT INTO solo_records (nickname, total_frames, best_lap_frames, avg_lap_frames) "
            "VALUES (?, ?, ?, ?)", ("legacy_user", 5000, 1000, 1100.0))

    # 새 RankingDB 가 마이그레이션
    db = RankingDB(str(db_path))
    rows = db.top(n=10, map_name=LEGACY_MAP_NAME)
    assert len(rows) == 1
    assert rows[0][0] == "legacy_user"
    assert rows[0][5] == LEGACY_MAP_NAME   # 자동 default
