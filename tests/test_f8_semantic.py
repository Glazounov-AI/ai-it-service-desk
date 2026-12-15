import httpx
import pytest
from fastapi.testclient import TestClient
from service_desk.api import create_app
from service_desk.config import Settings

@pytest.mark.parametrize('messages,expected', [
    (['Как изменить пароль своей учётной записи Windows?'], 'Открыть корпоративную страницу'),
    (['Как изменить пароль Windows?'], 'Открыть корпоративную страницу'),
    (['Я забыл пароль от Windows'], 'Текущий пароль неизвестен'),
    (['В Outlook не работает почта','Интернет работает, сайты открываются.','Outlook работает в автономном режиме.'], 'веб-интерфейс'),
    (['непонятно','непонятно'], 'Не удалось определить задачу'),
])
def test_quality(tmp_path,messages,expected):
    calls=[]
    def upstream(req):
        import json
        payload=json.loads(req.content); calls.append(req.url.path)
        if req.url.path=='/retrieve':
            return httpx.Response(200,json={'strategy':'targeted' if 'sources' in payload else 'semantic','chunks':[{'source':payload.get('sources',['KB-008.md'])[0],'text':'approved'}],'usage':{'input_tokens':0,'output_tokens':0,'embedding_tokens':1}})
        assert payload['profile']=='it_service_desk_semantic'
        q=payload['input']['query']; action=payload['input']['current_action']
        c=dict(domain='it_support',category='ACCESS',subcategory='PASSWORD',intent='request_instruction',confidence=.95,needs_clarification=False,relation='new_issue',outcome=None,password_task='change')
        if 'забыл' in q: c['password_task']='forgotten'
        if 'Outlook' in q or 'Интернет' in q:
            c.update(category='EMAIL',subcategory='SEND_RECEIVE',password_task=None,intent='report_issue')
        if action:
            c.update(relation='current_action',outcome='check_positive' if 'Интернет' in q else 'check_negative',intent='provide_details')
        if q=='непонятно': c.update(domain='uncertain',category=None,subcategory=None,needs_clarification=True,password_task=None,relation='uncertain')
        return httpx.Response(200,json={'profile':payload['profile'],'result':c,'usage':{'input_tokens':10,'output_tokens':5}})
    settings=Settings(db_path=str(tmp_path/'db'),managed_diagnostics=True,diagnostic_lookup='local',generation_enabled=True,generation_key='test',semantic_quality=True)
    with TestClient(create_app(settings,httpx.MockTransport(upstream))) as c:
        sid=c.post('/sessions',json={'user_id':'test'}).json()['id']; url=f'/sessions/{sid}'
        for q in messages:
            response=c.post(url+'/messages',json={'query':q}); assert response.status_code==200,response.text
        assert expected in response.json()['answer']
        assert calls.count('/generate')==len(messages)
        if len(messages)==3:
            case=c.get(url+'/diagnostic-case').json(); assert [a['result'] for a in case['actions'][:2]]==['check_positive','check_negative']

@pytest.mark.parametrize('reply', ['Другой вопрос о принтере', 'Новая проблема с принтером'])
def test_quality_new_issue_cannot_loop(tmp_path, reply):
    import json
    def upstream(req):
        payload=json.loads(req.content)
        if req.url.path == '/retrieve':
            return httpx.Response(200,json={'strategy':'targeted','chunks':[{'source':'KB-008.md','text':'approved'}],'usage':{}})
        q=payload['input']['query']
        pair=('EMAIL','SEND_RECEIVE') if q=='Outlook' else ('HARDWARE','PRINTER')
        return httpx.Response(200,json={'profile':payload['profile'],'result':dict(domain='it_support',category=pair[0],subcategory=pair[1],intent='report_issue',confidence=.95,needs_clarification=False,relation='new_issue',outcome=None,password_task=None),'usage':{}})
    settings=Settings(db_path=str(tmp_path/'db'),managed_diagnostics=True,diagnostic_lookup='local',generation_enabled=True,generation_key='test',semantic_quality=True)
    with TestClient(create_app(settings,httpx.MockTransport(upstream))) as c:
        sid=c.post('/sessions',json={'user_id':'test'}).json()['id']; url=f'/sessions/{sid}'
        for q in ['Outlook',reply,reply]:
            r=c.post(url+'/messages',json={'query':q}); assert r.status_code==200,r.text
        assert 'новую задачу' in r.json()['answer']
        case=c.get(url+'/diagnostic-case').json()
        assert case['category']=='EMAIL'
        assert case['actions'][0]['unrecognized_replies']==0
