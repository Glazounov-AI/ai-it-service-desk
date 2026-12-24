import pytest
from service_desk.operator_auth import OperatorAuth, password_hash
from service_desk.storage import SQLiteRepository, SessionError

def test_scoped_login(tmp_path, monkeypatch):
    monkeypatch.setenv("SERVICE_DESK_OPERATOR_PASSWORD_HASH", password_hash("correct-password"))
    auth = OperatorAuth(SQLiteRepository(tmp_path / "app.db"))
    for _ in range(10):
        with pytest.raises(SessionError): auth.login("wrong", "a")
    with pytest.raises(SessionError): auth.login("correct-password", "a")
    assert auth.identify(auth.login("correct-password", "b"))
