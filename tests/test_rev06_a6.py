import pytest
from service_desk.operator_credentials import Credentials, minimum, validate
from service_desk.operator_auth import OperatorAuth
from service_desk.storage import SQLiteRepository


def test_default_and_override(monkeypatch):
    monkeypatch.delenv('SERVICE_DESK_OPERATOR_PASSWORD_MIN_LENGTH', raising=False)
    assert minimum() == 8
    validate('12345678')
    with pytest.raises(ValueError):
        validate('1234567')
    monkeypatch.setenv('SERVICE_DESK_OPERATOR_PASSWORD_MIN_LENGTH', '12')
    with pytest.raises(ValueError):
        validate('12345678')
    validate('123456789012')


def test_eight_character_change(tmp_path, monkeypatch):
    monkeypatch.delenv('SERVICE_DESK_OPERATOR_PASSWORD_MIN_LENGTH', raising=False)
    path = tmp_path / 'credentials.db'
    Credentials.initialize(path, 'original-password')
    monkeypatch.setenv('SERVICE_DESK_OPERATOR_CREDENTIAL_DB', str(path))
    auth = OperatorAuth(SQLiteRepository(tmp_path / 'app.db'))
    session = auth.login('original-password')
    auth.change_password(session, 'original-password', '12345678')
    assert not auth.identify(session)
    assert auth.identify(auth.login('12345678'))
