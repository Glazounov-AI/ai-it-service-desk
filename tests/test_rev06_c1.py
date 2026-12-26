import asyncio
from types import SimpleNamespace
import pytest
from service_desk.classification.models import Classification
from service_desk.classification.classifier import Classifier
from service_desk.diagnostic_case import DiagnosticCase, DiagnosticAction, Evidence
from service_desk.decision import DecisionEngine
from service_desk.semantic import interpret_turn
from service_desk.action_results import reported_error_code


def case(**kwargs):
    return DiagnosticCase(session_id='test',created_at='now',updated_at='now',**kwargs)

@pytest.mark.parametrize('pending,category,subcategory',[(False,'ACCESS','PASSWORD'),(True,'EMAIL','SEND_RECEIVE'),(True,'EMAIL','OUTLOOK_START')])
def test_new_issue_preserves_case(pending,category,subcategory):
    old=case(category='EMAIL',subcategory='SEND_RECEIVE' if pending else None,issue_summary='Почта',confirmed_facts=[Evidence(message_id=1,text='Почта')],actions=[DiagnosticAction(action_id='a',instruction='Проверить интернет',action_type='check')] if pending else [])
    classifier=Classifier()
    async def generate(*args,**kwargs):
        return dict(domain='it_support',category=category,subcategory=subcategory,intent='report_issue',confidence=.95,needs_clarification=False,relation='new_issue',outcome=None,password_task='change' if category=='ACCESS' else None),{}
    async def context(*args): return []
    rag=SimpleNamespace(settings=SimpleNamespace(semantic_quality=True,semantic_mode='QUALITY',generation_enabled=True,generation_confidence_threshold=.8),generate_classification=generate,semantic_context=context)
    safe=SimpleNamespace(text='Новая задача',flags=[])
    c,outcome,password=asyncio.run(interpret_turn(rag,classifier,safe,classifier.classify(safe.text),old,[]))
    assert c.generation_reason=='semantic_new_issue_pending'
    status='awaiting_result' if pending else 'clarifying'
    updated,target,result=asyncio.run(DecisionEngine().decide(old,2,safe,c,status,rag,semantic_outcome=outcome,password_task=password))
    assert updated==old and target==status and 'новую задачу' in result.answer

@pytest.mark.parametrize('text,expected',[('Ошибка 691',True),('Код ошибки: 0x80070005',True),('Ошибка 691?',False),('Возможно ошибка 691',False),('691',False),('Ошибки нет',False)])
def test_explicit_error_code(text,expected):
    assert reported_error_code(text)==expected

@pytest.mark.parametrize('historical',[True,False])
def test_vpn_error_evidence(historical):
    engine=DecisionEngine(); article=engine.articles['VPN','CONNECTION']; steps=[x.strip() for x in article['user_actions'].split('|')]
    old=case(category='VPN',subcategory='CONNECTION',confirmed_facts=[Evidence(message_id=1,text='Ошибка 691' if historical else 'VPN не работает'),Evidence(message_id=2,text='Интернет работает')],actions=[DiagnosticAction(action_id='KB-010:1',instruction=steps[0],status='completed',result='check_positive',evidence_message_id=2,action_type='check'),DiagnosticAction(action_id='KB-010:2',instruction=steps[1],action_type='remediation')])
    c=Classification(domain='it_support',category='VPN',subcategory='CONNECTION',confidence=.95,method='llm',intent='provide_details')
    rag=SimpleNamespace(settings=SimpleNamespace(semantic_quality=True))
    updated,target,result=asyncio.run(engine.decide(old,3,SimpleNamespace(text='Не помогло',flags=[]),c,'awaiting_result',rag,semantic_outcome='not_resolved'))
    if historical:
        assert target=='escalation_required' and updated.actions[-1].evidence_message_id==1
        assert updated.actions[-1].result=='information_reported' and 'актуальность' in result.answer
    else:
        assert target=='awaiting_result' and updated.actions[-1].status=='suggested'
