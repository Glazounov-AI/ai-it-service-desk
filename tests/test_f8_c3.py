import asyncio
from types import SimpleNamespace
import pytest
from service_desk.classification.classifier import Classifier
from service_desk.diagnostic_case import DiagnosticAction
from service_desk.semantic import interpret_turn

@pytest.mark.parametrize('text,proposed,expected',[
    ('работает','not_resolved','check_positive'),
    ('работает','resolved','check_positive'),
    ('работает',None,'check_positive'),
    ('не работает','resolved','check_negative'),
    ('работает?', 'resolved',None),
])
def test_check_reconciliation(text,proposed,expected):
    classifier=Classifier()
    async def generate(*args,**kwargs):
        return dict(domain='it_support',category='EMAIL',subcategory='SEND_RECEIVE',intent='provide_details',confidence=.95,needs_clarification=False,relation='current_action',outcome=proposed,password_task=None),{}
    rag=SimpleNamespace(settings=SimpleNamespace(semantic_mode='QUALITY',generation_enabled=True,generation_confidence_threshold=.8),generate_classification=generate)
    case=SimpleNamespace(category='EMAIL',subcategory='SEND_RECEIVE',priority='normal',actions=[DiagnosticAction(action_id='KB-008:3',instruction='Проверить работает ли почта через веб-интерфейс Microsoft 365',action_type='check')])
    result,outcome,_=asyncio.run(interpret_turn(rag,classifier,SimpleNamespace(text=text,flags=[]),classifier.classify(text),case,[]))
    assert outcome==expected

@pytest.mark.parametrize('subcategory,clarify',[('PASSWORD',True),(None,True),('PASSWORD',False)])
def test_new_issue_pending(subcategory,clarify):
    classifier=Classifier(); text='Как изменить пароль Windows?'
    async def generate(*args,**kwargs):
        return dict(domain='it_support',category='ACCESS',subcategory=subcategory,intent='request_instruction',confidence=.85,needs_clarification=clarify,relation='new_issue',outcome=None,password_task='change'),{}
    rag=SimpleNamespace(settings=SimpleNamespace(semantic_mode='QUALITY',generation_enabled=True,generation_confidence_threshold=.8),generate_classification=generate)
    case=SimpleNamespace(category='VPN',subcategory='CONNECTION',actions=[DiagnosticAction(action_id='KB-010:1',instruction='Проверить интернет',action_type='check')])
    result,outcome,_=asyncio.run(interpret_turn(rag,classifier,SimpleNamespace(text=text,flags=[]),classifier.classify(text),case,[]))
    assert result.generation_reason=='semantic_new_issue_pending'
    assert result.category=='ACCESS' and outcome is None
