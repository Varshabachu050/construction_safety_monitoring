import sqlite3

import pytest

from database import db
from database.models import TABLES


def test_all_tables_exist():
    names = {r["name"] for r in db.query("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert set(TABLES) <= names


def test_insert_update_delete_with_cascade(video_id):
    worker = db.insert("workers", {"video_id": video_id, "track_id": 1})
    db.insert("incidents", {"video_id": video_id, "worker_id": worker, "track_id": 1,
                            "violation_type": "no_vest", "confidence": 0.7})
    db.update("videos", video_id, {"status": "completed"})
    assert db.query_one("SELECT status FROM videos")["status"] == "completed"
    db.delete("videos", video_id)
    assert db.query("SELECT * FROM workers") == [] and db.query("SELECT * FROM incidents") == []


def test_foreign_keys_are_enforced():
    with pytest.raises(sqlite3.IntegrityError):
        db.insert("workers", {"video_id": 999, "track_id": 1})


def test_unknown_table_is_refused():
    with pytest.raises(ValueError):
        db.insert("users; DROP TABLE videos", {"a": 1})
