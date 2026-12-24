import pytest
from service_desk.operator_auth import OperatorAuth
from service_desk.operator_credentials import Credentials
from service_desk.storage import SQLiteRepository, SessionError

def test_change_and_reset(tmp_path, monkeypatch):
    path=tmp_path/'credentials.db'
    store=Credentials.initialize(path,'original-password')
    monkeypatch.setenv('SERVICE_DESK_OPERATOR_CREDENTIAL_DB',str(path))
    repo=SQLiteRepository(tmp_path/'app.db')
    auth=OperatorAuth(repo)
    a=auth.login('original-password')
    b=auth.login('original-password')
    auth.change_password(a,'original-password','replacement-password')
    assert not auth.identify(a) and not auth.identify(b)
    with pytest.raises(SessionError): auth.login('original-password')
    c=OperatorAuth(repo).login('replacement-password')
    store.reset('emergency-password')
    assert not auth.identify(c)
    assert auth.identify(auth.login('emergency-password'))

def test_no_overwrite(tmp_path):
    path=tmp_path/'credentials.db'
    Credentials.initialize(path,'original-password')
    with pytest.raises(FileExistsError): Credentials.initialize(path,'replacement-password')
