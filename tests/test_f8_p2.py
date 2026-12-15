from service_desk.semantic_cache import SemanticCache
from service_desk.config import Settings
from service_desk.action_results import interpret_pending
from types import SimpleNamespace

def test_cache_scope_and_capacity():
    c = SemanticCache(1, 60)
    a = c.key({'query':'x'}, 'a'); b = c.key({'query':'x'}, 'b')
    assert a != b
    c.put(a, {'result':1}); assert c.get(a) == {'result':1}
    assert c.get(b) is None
    c.put(b, {'result':2}); assert c.get(a) is None
    assert c.key({}, None) is None

def test_modes(monkeypatch):
    monkeypatch.setenv('SERVICE_DESK_SEMANTIC_MODE','FALLBACK')
    assert Settings.from_env().semantic_mode == 'FALLBACK'

def test_configured_vpn_rule():
    a = SimpleNamespace(instruction='Проверить, запущен ли VPN-клиент', action_type='check')
    assert interpret_pending(a,'VPN-клиент запущен') == 'check_positive'
