from concurrent.futures import ThreadPoolExecutor
from service_desk.storage import SQLiteRepository
from service_desk.config import Settings
from service_desk.rag_client import RagClient
import httpx
import asyncio


def test_parallel_create(tmp_path):
    repo = SQLiteRepository(tmp_path / 'db')
    with ThreadPoolExecutor(max_workers=20) as pool:
        rows = list(pool.map(repo.create, ['alice'] * 500))
    assert len({r['id'] for r in rows}) == 500
    assert all(repo.get(r['id'])['user_id'] == 'alice' for r in rows)


def test_exact_client():
    import json
    def handler(req):
        body = json.loads(req.content)
        assert body['exact_sources'] is True
        return httpx.Response(200, json=dict(query=body['query'], answer='test', model='test', from_cache=False, strategy='exact', retrieved_sources=[{'source':'KB-007.md'}]))
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result = await RagClient(client, Settings()).query('test', ['KB-007.md'], exact=True)
            assert result.strategy == 'exact'
    asyncio.run(run())
