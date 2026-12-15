import asyncio
from types import SimpleNamespace
import pytest
from service_desk.classification.classifier import Classifier
from service_desk.semantic import interpret_turn

@pytest.mark.parametrize('text,category,subcategory,password',[
    ('не работает VPN','VPN','CONNECTION',None),
    ('не работает почта','EMAIL','SEND_RECEIVE',None),
    ('как изменить пароль Windows?','ACCESS','PASSWORD','change'),
    ('не работает VPN','EMAIL',None,None),
])
def test_high_confidence_partial(text,category,subcategory,password):
    classifier=Classifier()
    async def context(text): return []
    async def generate(*args,**kwargs):
        return dict(domain='it_support',category=category,subcategory=subcategory,intent='report_issue',confidence=.95,needs_clarification=True,relation='new_issue',outcome=None,password_task=password,clarification_question='Уточните симптом'),{'input_tokens':100,'output_tokens':20}
    rag=SimpleNamespace(settings=SimpleNamespace(semantic_mode='QUALITY',generation_enabled=True,generation_confidence_threshold=.8),semantic_context=context,generate_classification=generate)
    case=SimpleNamespace(category=None,subcategory=None,actions=[])
    result,outcome,task=asyncio.run(interpret_turn(rag,classifier,SimpleNamespace(text=text,flags=[]),classifier.classify(text),case,[]))
    assert result.category==category and result.method=='llm' and outcome is None
    assert result.subcategory==(subcategory if password else None)
    assert result.needs_clarification==(password is None)
    assert task==password
