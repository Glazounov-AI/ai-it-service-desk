from service_desk.storage import SQLiteRepository
import pytest

@pytest.mark.parametrize('mode,expected',[('FULL',2),('NORMAL',1)])
def test_sqlite_synchronous(tmp_path, monkeypatch, mode, expected):
    monkeypatch.setenv('SERVICE_DESK_SQLITE_SYNCHRONOUS',mode)
    repo=SQLiteRepository(tmp_path/'test.db')
    with repo.connection() as db:
        assert db.execute('PRAGMA synchronous').fetchone()[0]==expected
