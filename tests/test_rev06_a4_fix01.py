import sqlite3
import pytest
from service_desk.storage import SQLiteRepository
from service_desk.operator_auth import OperatorAuth

@pytest.mark.parametrize("legacy", [False, True])
def test_scoped_schema_restart(tmp_path, legacy):
    path = tmp_path / "app.db"
    repo = SQLiteRepository(path)
    sid = repo.create("test")["id"]
    with repo.connection(write=True) as db:
        if legacy:
            db.execute("DROP TABLE operator_attempts_v2")
        else:
            db.execute("INSERT INTO operator_attempts_v2 VALUES ('a', 1, 2)")
    repo = SQLiteRepository(path)
    OperatorAuth(repo)
    assert repo.get(sid)["user_id"] == "test"
    with repo.connection() as db:
        assert db.execute("SELECT count(*) FROM operator_attempts_v2").fetchone()[0] == (0 if legacy else 1)
    SQLiteRepository(path)

def test_unknown_table_still_rejected(tmp_path):
    path = tmp_path / "app.db"
    repo = SQLiteRepository(path)
    with repo.connection(write=True) as db:
        db.execute("CREATE TABLE unexpected (id INTEGER)")
    with pytest.raises(RuntimeError, match="Unexpected or missing tables"):
        SQLiteRepository(path)
