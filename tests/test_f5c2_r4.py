import asyncio
import threading
from service_desk.performance import db_call
from service_desk.observability import request_id


def test_worker_preserves_context_and_leaves_loop():
    async def check():
        main = threading.get_ident()
        token = request_id.set('a'*32)
        try:
            def probe():
                return threading.get_ident(), request_id.get()
            worker, rid = await db_call(probe)
            assert worker != main
            assert rid == 'a'*32
        finally:
            request_id.reset(token)
    asyncio.run(check())
