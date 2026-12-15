import asyncio
from types import SimpleNamespace
import pytest
from service_desk.classification.classifier import Classifier
from service_desk.semantic import interpret_turn

@pytest.mark.parametrize('text,category,subcategory',[
    ('не работает vpn','VPN',None),('VPN не подключается','VPN','CONNECTION'),
    ('проблема с VPN','VPN',None),('Outlook','EMAIL',None),
    ('MFA','MFA',None),('нет сети','NETWORK',None),('пароль','ACCESS',None),
    ('компьютер','HARDWARE',None),('программа','SOFTWARE',None),
    ('принтер','HARDWARE','PRINTER'),('забыл пароль','ACCESS',None),
    ('ничего не работает',None,None)])
def test_uncertain_local(text,category,subcategory):
    classifier=Classifier(); baseline=classifier.classify(text)
    async def context(text): return []
    async def generate(*args,**kwargs):
        return dict(domain='uncertain',category=None,subcategory=None,intent='unknown',confidence=.4,needs_clarification=True,relation='uncertain',outcome=None,password_task=None),{}
    rag=SimpleNamespace(settings=SimpleNamespace(semantic_mode='QUALITY',generation_enabled=True,generation_confidence_threshold=.8),semantic_context=context,generate_classification=generate)
    case=SimpleNamespace(category=None,subcategory=None,actions=[])
    result,outcome,password=asyncio.run(interpret_turn(rag,classifier,SimpleNamespace(text=text,flags=[]),baseline,case,[]))
    assert (result.category,result.subcategory)==(category,subcategory)
    assert outcome is None and password is None
    if subcategory is None: assert result.needs_clarification

@pytest.mark.parametrize('domain,category,relation,pending',[
    ('out_of_scope',None,'uncertain',False),('it_support','EMAIL','new_issue',False),('uncertain',None,'current_action',True)])
def test_no_unsafe_fallback(domain,category,relation,pending):
    classifier=Classifier(); text='VPN не подключается'; baseline=classifier.classify(text)
    async def context(text): return []
    async def generate(*args,**kwargs):
        return dict(domain=domain,category=category,subcategory=None,intent='unknown',confidence=.4,needs_clarification=True,relation=relation,outcome=None,password_task=None),{}
    rag=SimpleNamespace(settings=SimpleNamespace(semantic_mode='QUALITY',generation_enabled=True,generation_confidence_threshold=.8),semantic_context=context,generate_classification=generate)
    action=SimpleNamespace(status='suggested',action_type='check',model_dump=lambda **kw:{})
    case=SimpleNamespace(category='VPN' if pending else None,subcategory='CONNECTION' if pending else None,actions=[action] if pending else [])
    result,outcome,_=asyncio.run(interpret_turn(rag,classifier,SimpleNamespace(text=text,flags=[]),baseline,case,[]))
    assert result.domain=='uncertain' and outcome is None
