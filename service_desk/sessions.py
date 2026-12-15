from .performance import db_call
from .clarification import resolve
import asyncio
from .diagnostic_case import observe
from .decision import DecisionEngine
from .diagnostic_preflight import preflight
from contextlib import contextmanager
from .context import build_context
from .rag_client import RagError
from .storage import SessionError


class SessionService:
    def __init__(self, repository, rag, consultation=None):
        self.repository = repository
        self.rag = rag
        self.consultation = consultation
        self.active = set()
        from .semantic_cache import SemanticCache
        self.semantic_cache = SemanticCache(rag.settings.semantic_cache_size, rag.settings.semantic_cache_ttl) if rag is not None else None
        self.engine = DecisionEngine() if rag is not None and rag.settings.managed_diagnostics else None

    @contextmanager
    def exclusive(self, sid):
        if sid in self.active:
            raise SessionError(409, 'Сессия уже обрабатывает запрос')
        self.active.add(sid)
        try:
            yield
        finally:
            self.active.remove(sid)

    async def consult(self, sid, query):
        with self.exclusive(sid):
            if self.consultation is None:
                raise RuntimeError('Consultation service required')
            safe, classification = self.consultation.prepare(query)
            session, case, history = await db_call(self.repository.turn_snapshot, sid)
            context = build_context(history, self.consultation.safety)
            message_id = await db_call(self.repository.append, sid, 'user', safe.text, {'classification': classification.model_dump()})
            try:
                async with asyncio.timeout(28):
                    outcome = password = None
                    if self.engine and self.rag.settings.semantic_quality:
                        from .semantic import interpret_turn
                        classification, outcome, password = await interpret_turn(self.rag, self.consultation.classifier, safe, classification, case, context, cache=self.semantic_cache)
                    else:
                        local = preflight(safe, classification, case, session["status"]) if self.engine else None
                        if self.engine and local is None:
                            local = resolve(safe, classification, case, session['status'], self.consultation.classifier)
                        classification = local if local is not None else await self.consultation.classify(safe, classification, context)
                    if self.engine:
                        status = session['status']
                        updated, target, result = await self.engine.decide(case, message_id, safe, classification, status, self.rag, semantic_outcome=outcome, password_task=password)
                        result = type(result).model_validate(self.consultation.safety.clean(result.model_dump()))
                        await db_call(self.repository.finish_diagnostic_turn, updated, status, target, result)
                        return result
                    updated = observe(case, message_id, safe.text, classification)
                    if updated != case:
                        await db_call(self.repository.save_case, updated)
                    result = await self.consultation.execute(safe, classification)
            except TimeoutError:
                raise RagError(504, 'Превышено общее время ожидания') from None
            await db_call(self.repository.append, sid, 'assistant', result.answer,
                                   result.model_dump(exclude={'query', 'answer'}))
            return result

    def close(self, sid):
        with self.exclusive(sid):
            return self.repository.transition(sid, 'closed')
