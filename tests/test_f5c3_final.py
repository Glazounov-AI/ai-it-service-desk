import pytest
from fastapi.testclient import TestClient
from service_desk.api import create_app
from service_desk.config import Settings
from service_desk.action_results import interpret

@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(db_path=str(tmp_path/'db'),managed_diagnostics=True,diagnostic_lookup='local'))) as c:
        yield c

def start(c):
    return '/sessions/'+c.post('/sessions',json={'user_id':'test'}).json()['id']

def send(c,u,q):
    r=c.post(u+'/messages',json={'query':q}); assert r.status_code==200,r.text; return r.json()

@pytest.mark.parametrize('q',['Где мне изменить эту настройку Windows?','Сменил телефон','Поменяла телефон!'])
def test_clarification(client,q):
    u=start(client); r=send(client,u,q)
    assert r['classification']['needs_clarification'] and r['classification']['subcategory'] is None
    assert client.get(u).json()['status']=='clarifying'

@pytest.mark.parametrize('q',['Помогло','Сработало!','Проблема устранена'])
def test_resolution(client,q):
    u=start(client); send(client,u,'Outlook не запускается'); send(client,u,q)
    assert client.get(u).json()['status']=='resolved'
    a=client.get(u+'/diagnostic-case').json()['actions'][0]
    assert a['status']=='completed' and a['result']=='resolved' and a['evidence_message_id']

def test_no_false_resolution():
    assert interpret('remediation','Не помогло')=='not_resolved'
    assert interpret('check','Помогло') is None

def test_neutral_title(client):
    u=start(client); send(client,u,'Какой адрес у нашего внутреннего файлового сервера?')
    d=client.get(u+'/ticket-draft').json()
    assert d['title']=='Обращение по сетевому ресурсу' and d['assigned_group']=='Network'
