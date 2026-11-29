"""Content-free timing for local performance diagnostics."""
import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager
from .observability import request_id

log = logging.getLogger('uvicorn.error')


def detailed():
    return os.getenv('SERVICE_DESK_PERF_DETAIL', 'true').lower() == 'true'


async def db_call(fn, *args, **kwargs):
    queued = time.monotonic()
    def run():
        started = time.monotonic()
        try:
            return fn(*args, **kwargs)
        finally:
            if detailed():
                log.info('request_id=%s stage=worker queue_ms=%.1f execution_ms=%.1f operation=%s', request_id.get(), (started-queued)*1000, (time.monotonic()-started)*1000, fn.__name__)
    task = asyncio.create_task(asyncio.to_thread(run))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        # Keep session exclusivity until the already submitted DB operation ends.
        try:
            await task
        finally:
            raise


@asynccontextmanager
async def monitor_loop():
    async def monitor():
        while True:
            start = time.monotonic()
            await asyncio.sleep(.1)
            lag = max(0, (time.monotonic()-start-.1)*1000)
            if lag >= 20:
                log.info('stage=event_loop lag_ms=%.1f', lag)
    task = asyncio.create_task(monitor())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


class HttpTiming:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        start = time.monotonic()
        rid = ''
        status = 0
        first = None
        async def wrapped(message):
            nonlocal rid, status, first
            if message['type'] == 'http.response.start':
                status = message['status']
                rid = dict(message.get('headers', [])).get(b'x-request-id', b'').decode('ascii', errors='replace')
                first = (time.monotonic()-start)*1000
            await send(message)
        try:
            await self.app(scope, receive, wrapped)
        finally:
            log.info('request_id=%s stage=asgi status=%s first_ms=%s elapsed_ms=%.1f', rid, status, first, (time.monotonic()-start)*1000)
