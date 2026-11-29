import sqlite3
from service_desk.storage import SQLiteRepository


def test_wal_and_persistence(tmp_path):
    path = tmp_path / 'test.db'
    repo = SQLiteRepository(path)
    session = repo.create('alice')
    with sqlite3.connect(path) as db:
        assert db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
    assert SQLiteRepository(path).get(session['id'])['user_id'] == 'alice'
