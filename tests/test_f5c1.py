import hashlib
import json
import pytest
from fastapi.testclient import TestClient
from service_desk.api import create_app
from service_desk.config import Settings


def test_ownership(tmp_path):
    p = tmp_path/'users.json'
    p.write_text(json.dumps([{'id':name,'sha256':hashlib.sha256(name.encode()).hexdigest()} for name in ['alice','bob']]))
    with TestClient(create_app(Settings(users_file=str(p),db_path=str(tmp_path/'test.db')))) as client:
        a = {'Authorization':'Bearer alice'}
        b = {'Authorization':'Bearer bob'}
        assert client.post('/sessions',json={'user_id':'bob'}).status_code == 401
        assert client.post('/consult',json={'query':'VPN'}).status_code == 401
        created = client.post('/sessions',json={'user_id':'bob'},headers=a)
        assert created.status_code == 201
        assert created.json()['user_id'] == 'alice'
        path = '/sessions/'+created.json()['id']
        assert client.get(path,headers=a).status_code == 200
        for suffix in ['', '/messages','/diagnostic-case','/ticket-draft']:
            assert client.get(path+suffix,headers=b).status_code == 404
        for suffix in ['/messages','/ticket-draft','/close']:
            assert client.post(path+suffix,json={'query':'VPN'},headers=b).status_code == 404
        assert client.get('/identity',headers=a).json()['user_id'] == 'alice'


def test_missing_config(tmp_path):
    with pytest.raises(RuntimeError):
        with TestClient(create_app(Settings(users_file=str(tmp_path/'missing.json')))):
            pass


def test_access_denials_are_traced(tmp_path):
    p = tmp_path / 'users.json'
    p.write_text(json.dumps([{'id': name, 'sha256': hashlib.sha256(name.encode()).hexdigest()} for name in ['alice', 'bob']]))
    with TestClient(create_app(Settings(users_file=str(p), db_path=str(tmp_path / 'test.db')))) as client:
        rid = 'a' * 32
        a = {'Authorization': 'Bearer alice', 'X-Request-ID': rid}
        b = {'Authorization': 'Bearer bob', 'X-Request-ID': rid}
        path = '/sessions/' + client.post('/sessions', json={'user_id': 'alice'}, headers=a).json()['id']
        for method, url, headers, status in [
            ('GET', '/identity', {'X-Request-ID': rid}, 401),
            ('GET', '/identity', {'Authorization': 'Bearer invalid', 'X-Request-ID': rid}, 401),
            ('GET', path, b, 404),
            ('GET', path + '/messages', b, 404),
            ('POST', path + '/close', b, 404),
            ('GET', path, a, 200),
        ]:
            response = client.request(method, url, headers=headers)
            assert response.status_code == status
            assert response.headers['X-Request-ID'] == rid
            assert response.headers['Cache-Control'] == 'no-store'
        response = client.get('/identity', headers={'X-Request-ID': 'invalid'})
        assert response.status_code == 401
        assert len(response.headers['X-Request-ID']) == 32
        assert all(c in '0123456789abcdef' for c in response.headers['X-Request-ID'])
