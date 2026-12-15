import hashlib
import json
import httpx
import pytest
from fastapi.testclient import TestClient
from service_desk.api import create_app
from service_desk.config import Settings

ORIGIN = 'https://testserver'
HEADERS = {'Origin': ORIGIN}

def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

@pytest.fixture
def app(tmp_path, monkeypatch):
    users = tmp_path / 'users.json'
    users.write_text(json.dumps([{'id':'service','sha256':sha('service-test')}]))
    monkeypatch.setenv('SERVICE_DESK_PUBLIC_ACCESS','true')
    monkeypatch.setenv('SERVICE_DESK_PUBLIC_ORIGIN',ORIGIN)
    monkeypatch.setenv("SERVICE_DESK_OPERATOR_ORIGIN", ORIGIN)
    from service_desk.operator_auth import password_hash
    monkeypatch.setenv('SERVICE_DESK_OPERATOR_PASSWORD_HASH',password_hash('operator-test'))
    return create_app(Settings(db_path=str(tmp_path/'db'), users_file=str(users), managed_diagnostics=True), httpx.MockTransport(lambda r: httpx.Response(500)))

def test_product_lifecycle(app):
    with TestClient(app, base_url=ORIGIN) as c:
        assert c.post('/public/bootstrap').status_code == 403
        r=c.post('/public/bootstrap',headers=HEADERS)
        assert r.status_code == 200
        assert all(x in r.headers['set-cookie'].lower() for x in ('httponly','secure','samesite=strict'))
        token=c.cookies.get('sd_client')
        assert c.post('/sessions',json={'user_id':'service'}).status_code==403
        r=c.post('/sessions',json={'user_id':'service'},headers=HEADERS)
        assert r.status_code==201,r.text
        sid=r.json()['id']; url='/sessions/'+sid
        assert r.json()['user_id']!='service'
        assert c.post(url+'/ticket',headers=HEADERS).status_code==409
        assert c.post(url+'/messages',json={'query':'Дайте мне права администратора.'},headers=HEADERS).status_code==200
        r=c.post(url+'/ticket',headers=HEADERS)
        assert r.status_code==200,r.text
        assert c.post(url+'/ticket',headers=HEADERS).json()['number']==r.json()['number']
        assert c.get('/operator/tickets').status_code==401
        assert c.post('/operator/login',headers=HEADERS,json={'password':'operator-test'}).status_code==200
        op=HEADERS
        assert c.get('/operator/tickets/'+sid,headers=op).status_code==200
        for status in ('in_progress','resolved','closed'):
            r=c.post('/operator/tickets/'+sid,headers=op,json={'status':status,'note':'Проверено специалистом'})
            assert r.status_code==200,r.text
        assert c.get(url+'/ticket').json()['status']=='closed'
        assert len(c.get(url+'/ticket').json()['events'])==4
        c.cookies.clear()
        assert c.post('/public/bootstrap',headers=HEADERS).json()['sessions']==[]
        assert c.get(url).status_code==404
        assert c.post(url+'/ticket',headers=HEADERS).status_code==404
        assert c.get(url,headers={'Authorization':'Bearer service-test'}).status_code==404
        c.cookies.clear()
        c.cookies.set('sd_client', token, domain='testserver.local', path='/')
        assert c.get(url).status_code==200
        assert c.post('/public/logout',headers=HEADERS).status_code==200
        c.cookies.clear()
        c.cookies.set('sd_client', token, domain='testserver.local', path='/')
        assert c.get(url).status_code==401

def test_restart_and_limit(app):
    with TestClient(app,base_url=ORIGIN) as c:
        assert c.post('/public/bootstrap',headers=HEADERS).status_code==200
        token=c.cookies.get('sd_client')
        for _ in range(10):
            assert c.post('/sessions',headers=HEADERS,json={'user_id':'test'}).status_code==201
        assert c.post('/sessions',headers=HEADERS,json={'user_id':'test'}).status_code==429
    with TestClient(app,base_url=ORIGIN) as c:
        c.cookies.clear()
        c.cookies.set('sd_client', token, domain='testserver.local', path='/')
        assert len(c.post('/public/bootstrap',headers=HEADERS).json()['sessions'])==10
        assert c.post('/sessions',headers=HEADERS,json={'user_id':'test'}).status_code==429

def test_f6de_conversation(app):
    with TestClient(app,base_url=ORIGIN) as c:
        c.post('/public/bootstrap',headers=HEADERS)
        sid=c.post('/sessions',headers=HEADERS,json={'user_id':'test'}).json()['id']
        url='/sessions/'+sid
        c.post(url+'/messages',headers=HEADERS,json={'query':'Дайте мне права администратора.'})
        assert c.post(url+'/ticket',headers=HEADERS).status_code==200
        assert c.post('/operator/login',headers=HEADERS,json={'password':'operator-test'}).status_code==200
        op=HEADERS
        def update(status,note='',request_id=None):
            return c.post('/operator/tickets/'+sid,headers=op,json=dict(status=status,note=note,request_id=request_id))
        def action(status,note='',request_id=None):
            return c.post(url+'/ticket/action',headers=HEADERS,json=dict(status=status,note=note,request_id=request_id))
        assert update('in_progress').status_code==200
        assert update('waiting_for_user').status_code==422
        assert update('waiting_for_user','Уточните ошибку').status_code==200
        assert action('message','Ошибка 809','one').json()['status']=='in_progress'
        assert action('message','Ошибка 809','one').status_code==200
        assert len([e for e in c.get(url+'/ticket').json()['events'] if e['note']=='Ошибка 809'])==1
        assert update('in_progress','Проверяем').status_code==200
        assert update('resolved','Проверьте подключение').status_code==200
        assert action('reject','Не помогло').json()['status']=='in_progress'
        assert action('closed').json()['status']=='closed'
        assert update('in_progress').status_code==409
        assert action('message','Еще вопрос').status_code==409

def test_operator_session_security(app, monkeypatch):
    from service_desk import operator_auth
    with TestClient(app,base_url=ORIGIN) as c:
        assert c.post('/operator/login',json={'password':'operator-test'}).status_code==403
        assert c.post('/operator/login',headers=HEADERS,json={'password':'bad'}).status_code==401
        r=c.post('/operator/login',headers=HEADERS,json={'password':'operator-test'})
        assert r.status_code==200
        assert all(x in r.headers['set-cookie'].lower() for x in ('httponly','secure','samesite=strict','max-age=28800'))
        token=c.cookies.get('sd_operator')
        assert c.get('/operator/tickets').status_code==200
        assert c.post('/operator/logout').status_code==403
        assert c.post('/operator/logout',headers=HEADERS).status_code==200
        assert not app.state.operator.identify(token)
        assert c.get('/operator/tickets').status_code==401
        assert c.post('/operator/login',headers=HEADERS,json={'password':'operator-test'}).status_code==200
        token=c.cookies.get('sd_operator')
        now=operator_auth.time.time()
        monkeypatch.setattr(operator_auth.time,'time',lambda:now+28800)
        assert not app.state.operator.identify(token)

def test_unregistered_persistence_and_direct_resolution(app):
    with TestClient(app,base_url=ORIGIN) as c:
        c.post('/public/bootstrap',headers=HEADERS)
        token=c.cookies.get('sd_client')
        sid=c.post('/sessions',headers=HEADERS,json={'user_id':'test'}).json()['id']
        url='/sessions/'+sid
        assert c.post(url+'/messages',headers=HEADERS,json={'query':'Дайте мне права администратора.'}).status_code==200
        with app.state.sessions.repository.connection() as db:
            for table in ('messages','diagnostic_cases','ticket_drafts'):
                assert db.execute(f'SELECT count(*) FROM {table} WHERE session_id=?',(sid,)).fetchone()[0]>0
            assert db.execute('SELECT count(*) FROM registered_tickets WHERE session_id=?',(sid,)).fetchone()[0]==0
    with TestClient(app,base_url=ORIGIN) as c:
        c.cookies.clear()
        c.cookies.set('sd_client', token, domain='testserver.local', path='/')
        assert c.get(url+'/messages').status_code==200
        assert c.post(url+'/ticket',headers=HEADERS).status_code==200
        assert c.post('/operator/login',headers=HEADERS,json={'password':'operator-test'}).status_code==200
        body=dict(status='resolved',note='Проверено',request_id='retry')
        for _ in range(2):
            assert c.post('/operator/tickets/'+sid,headers=HEADERS,json=body).status_code==200
        assert len(c.get(url+'/ticket').json()['events'])==2

def test_operator_rate_limit(app):
    with TestClient(app,base_url=ORIGIN) as c:
        for _ in range(10):
            assert c.post('/operator/login',headers=HEADERS,json={'password':'bad'}).status_code==401
        assert c.post('/operator/login',headers=HEADERS,json={'password':'operator-test'}).status_code==429
