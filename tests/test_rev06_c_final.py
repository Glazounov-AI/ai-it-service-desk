import asyncio
from types import SimpleNamespace
import pytest
from service_desk.classification.classifier import Classifier
from service_desk.diagnostic_case import DiagnosticCase, DiagnosticAction
from service_desk.decision import DecisionEngine
from service_desk.semantic import interpret_turn
from service_desk.action_results import kind

@pytest.mark.parametrize('pair', [('VPN','CONNECTION'), ('EMAIL','SEND_RECEIVE')])
@pytest.mark.parametrize('outcome', ['not_performed', None])
def test_uncertain_or_unperformed_is_bounded(pair, outcome):
    engine=DecisionEngine(); classifier=Classifier(); article=engine.articles[pair]
    step=next(x.strip() for x in article['user_actions'].split('|') if kind(article,x.strip())=='remediation')
    case=DiagnosticCase(session_id='test',created_at='now',updated_at='now',category=pair[0],subcategory=pair[1],actions=[DiagnosticAction(action_id='test:1',instruction=step,action_type='remediation')])
    calls=[]
    async def generate(payload, **kwargs):
        calls.append(payload)
        return dict(domain='it_support',category=pair[0],subcategory=pair[1],intent='provide_details',confidence=.95,needs_clarification=outcome is None,relation='current_action',outcome=outcome,password_task=None), {'input_tokens':10,'output_tokens':5}
    rag=SimpleNamespace(settings=SimpleNamespace(semantic_quality=True,semantic_mode='QUALITY',generation_enabled=True,generation_confidence_threshold=.8),generate_classification=generate)
    status='awaiting_result'
    for mid in (1,2):
        safe=SimpleNamespace(text='Не выполнил' if outcome else 'Не совсем понятно',flags=[])
        c,o,p=asyncio.run(interpret_turn(rag,classifier,safe,classifier.classify(safe.text),case,[]))
        case,status,_=asyncio.run(engine.decide(case,mid,safe,c,status,rag,semantic_outcome=o,password_task=p))
        assert case.actions[0].status=='suggested'
        assert case.actions[0].evidence_message_id is None
        assert case.actions[0].unrecognized_replies==mid
        assert status==('awaiting_result' if mid==1 else 'escalation_required')
    assert len(calls)==2 and all(x['current_action']['action_id']=='test:1' for x in calls)
