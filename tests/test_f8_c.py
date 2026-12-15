import asyncio
import pytest
from types import SimpleNamespace
from service_desk.semantic import interpret_turn
from service_desk.classification.models import Classification
from service_desk.observability import stage
from service_desk.storage import SessionError


@pytest.mark.parametrize('text,outcome',[('ошибка 809','information_reported'),('Не отображается','information_unavailable'),('Код ошибки: 0x80070005','information_reported')])
def test_explicit_information(text,outcome):
    pair=('VPN','CONNECTION')
    rag=SimpleNamespace(settings=SimpleNamespace(semantic_mode='QUALITY'))
    classifier=SimpleNamespace(pairs={pair:'normal'})
    safe=SimpleNamespace(flags=[],text=text)
    baseline=Classification(domain='uncertain',confidence=.4,method='rules')
    case=SimpleNamespace(category=pair[0],subcategory=pair[1],priority='normal',actions=[SimpleNamespace(status='suggested',action_type='information',instruction='Зафиксировать текст или код ошибки')])
    result=asyncio.run(interpret_turn(rag,classifier,safe,baseline,case,[]))
    assert result[1]==outcome
    assert result[0].generation_reason=='semantic_explicit_information'

def test_expected_http_outcome(caplog):
    import logging
    with caplog.at_level(logging.INFO,logger='uvicorn.error'):
        with pytest.raises(SessionError):
            with stage('sqlite_sql'):
                raise SessionError(404,'missing')
    assert 'outcome=http_404' in caplog.text
