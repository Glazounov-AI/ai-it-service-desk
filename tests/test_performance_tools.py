import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('benchmark', Path(__file__).resolve().parents[1] / 'scripts/performance/run_benchmark.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


def test_percentiles():
    assert b.percentile(list(range(1, 101)), .95) == 95
    assert b.percentile([], .95) is None


def test_usage_combines_generation_and_retrieval():
    assert b.usage({'usage': {'input_tokens': 5, 'embedding_tokens': None}, 'classification': {'generation_usage': {'input_tokens': 7, 'output_tokens': 2}}}) == {'input_tokens': 12, 'output_tokens': 2}
    assert b.usage([]) == {}


def test_summary():
    row = dict(elapsed_ms=10, passed=True, status=404, trace_ok=True, usage={}, usage_unknown=False)
    result = b.summarize([row], 2)
    assert result['p95'] == 10
    assert result['rps'] == .5
    assert result['passed'] == 1


def test_failed_generation_usage_is_unknown():
    d = {'classification': {'generation_reason': 'generation_timeout', 'generation_http_status': 504, 'generation_usage': {}}}
    assert b.diagnostics(d, 200, 'consult')['usage_unknown']
    assert not b.diagnostics({}, 200, 'local_diagnostic')['usage_unknown']
    assert b.diagnostics({'usage': {'embedding_tokens': None}}, 200, '/retrieve')['usage_unknown']
