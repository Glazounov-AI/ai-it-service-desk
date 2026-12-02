import pytest
import httpx
from fastapi.testclient import TestClient
from service_desk.action_results import interpret_pending
from service_desk.diagnostic_case import DiagnosticAction
from service_desk.api import create_app
from service_desk.config import Settings


@pytest.mark.parametrize('kind,instruction,text,expected', [
    ('remediation','Закрыть все процессы Outlook через Диспетчер задач','Закрыл все процессы Outlook, но это не помогло','not_resolved'),
    ('remediation','Закрыть все процессы Outlook через Диспетчер задач','Я закрыла все процессы Outlook — проблема осталась.','not_resolved'),
    ('remediation','Повторно запустить Outlook','Перезапустил Outlook, но не помогло','not_resolved'),
    ('remediation','Перезагрузить компьютер','Перезагрузила компьютер, всё заработало','resolved'),
    ('remediation','Переподключить кабель','Переподключил сетевой кабель, ничего не изменилось','not_resolved'),
    ('remediation','Повторить печать','Выполнил, но не помогло','not_resolved'),
    ('remediation','Повторить печать','Я сделала этот шаг','unknown'),
    ('remediation','Повторить печать','Не смог выполнить, не помогло','not_performed'),
    ('remediation','Повторить печать','Ещё не пробовал','not_performed'),
    ('remediation','Повторить печать','Выполнил, но не помогло?',None),
    ('remediation','Повторить печать','Перезагрузил компьютер, но не помогло',None),
    ('remediation','Повторить печать','Выполнил, но не помогло. Теперь работает',None),
    ('check','Проверить подключение','Проверил, не подключён','check_negative'),
    ('check','Проверить подключение','Проверила, подключён','check_positive'),
    ('check','Проверить подключение','Проверил, но не уверен',None),
    ('information','Зафиксировать текст ошибки','Посмотрел, ошибки нет','information_unavailable'),
    ('information','Зафиксировать текст ошибки','Проверил, код ошибки: 0x80070005','information_reported'),
    ('information','Зафиксировать текст ошибки','Выполнил, но не помогло',None),
])
def test_typed_reports(kind,instruction,text,expected):
    action=DiagnosticAction(action_id='test',instruction=instruction,action_type=kind)
    assert interpret_pending(action,text)==expected


def test_outlook_continuation_without_provider(tmp_path):
    calls=[]
    def upstream(request):
        calls.append(request.url.path)
        return httpx.Response(503)
    settings=Settings(db_path=str(tmp_path/'db'),managed_diagnostics=True,diagnostic_lookup='local',generation_enabled=True,generation_key='test')
    with TestClient(create_app(settings,httpx.MockTransport(upstream))) as c:
        sid=c.post('/sessions',json={'user_id':'test'}).json()['id']
        url=f'/sessions/{sid}'
        for text in ['Outlook не запускается','Закрыл все процессы Outlook, но это не помогло']:
            r=c.post(url+'/messages',json={'query':text})
            assert r.status_code==200,r.text
        assert r.json()['classification']['intent']=='report_failure'
        assert r.json()['classification']['method']=='rules'
        assert r.json()['classification']['generation_usage']=={}
        assert 'Повторно запустить Outlook' in r.json()['answer']
        case=c.get(url+'/diagnostic-case').json()
        assert case['revision']==2
        assert case['actions'][0]['result']=='not_resolved'
        assert case['actions'][0]['unrecognized_replies']==0
        assert case['actions'][0]['evidence_message_id'] is not None
        assert case['actions'][1]['status']=='suggested'
        assert calls==[]


def test_unperformed_not_completed(tmp_path):
    def upstream(request):
        raise AssertionError('Unexpected upstream')
    settings=Settings(db_path=str(tmp_path/'db'),managed_diagnostics=True,diagnostic_lookup='local',generation_enabled=True,generation_key='test')
    with TestClient(create_app(settings,httpx.MockTransport(upstream))) as c:
        sid=c.post('/sessions',json={'user_id':'test'}).json()['id']
        url=f'/sessions/{sid}'
        for text in ['Outlook не запускается','Ещё не пробовал','Не смог выполнить']:
            r=c.post(url+'/messages',json={'query':text})
            assert r.status_code==200,r.text
            assert r.json()['classification']['generation_usage']=={}
        case=c.get(url+'/diagnostic-case').json()
        assert case['actions'][0]['status']=='suggested'
        assert case['actions'][0]['evidence_message_id'] is None
        assert c.get(url).json()['status']=='ticket_draft_ready'
