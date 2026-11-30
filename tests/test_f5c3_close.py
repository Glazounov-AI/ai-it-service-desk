import httpx
from fastapi.testclient import TestClient
from service_desk.api import create_app
from service_desk.config import Settings
from service_desk.decision import DecisionEngine


def test_all_procedures_offline(tmp_path):
    def no_network(request):
        raise AssertionError('Unexpected upstream request')
    with TestClient(create_app(Settings(db_path=str(tmp_path/'db'), local_procedures=True), httpx.MockTransport(no_network))) as c:
        articles = DecisionEngine().articles
        assert len(articles) == 16
        for article in articles.values():
            r = c.get('/procedures/'+article['article_id'])
            assert r.status_code == 200
            data = r.json()
            for field in ('expected_result','escalation_condition','support_group'):
                assert article[field] in data['answer']
            for step in article['user_actions'].split('|'):
                assert step.strip() in data['answer']
            assert data['usage'] == dict(input_tokens=0,output_tokens=0,embedding_tokens=0)
            assert 'Заявка автоматически не отправляется.' in data['answer']
        assert c.get('/procedures/KB-999').status_code == 404
        r = c.post('/consult',json={'query':'Outlook не запускается'})
        assert r.status_code == 200
        assert r.json()['model'] == 'local-procedure'


def test_procedure_protected(tmp_path):
    import hashlib, json
    users=tmp_path/'users.json'
    users.write_text(json.dumps([{'id':'alice','sha256':hashlib.sha256(b'test-token').hexdigest()}]))
    with TestClient(create_app(Settings(db_path=str(tmp_path/'db'),users_file=str(users),local_procedures=True))) as c:
        assert c.get('/procedures/KB-001').status_code == 401
        assert c.get('/procedures/KB-001',headers={'Authorization':'Bearer test-token'}).status_code == 200


def test_disabled(tmp_path):
    with TestClient(create_app(Settings(db_path=str(tmp_path/'db')))) as c:
        assert c.get('/procedures/KB-001').status_code == 404
