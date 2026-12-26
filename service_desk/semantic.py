"""Opt-in quality path; model outputs are proposals, never state transitions."""
import logging
import time
from .action_results import interpret_pending
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .classification.hybrid import Candidate
from .classification.models import Classification
from .rag_client import RagError
from .observability import request_id

class SemanticCandidate(Candidate):
    relation: Literal['new_issue', 'current_issue', 'current_action', 'uncertain']
    outcome: Literal['check_positive','check_negative','information_reported','information_unavailable','resolved','not_resolved','unknown','not_performed'] | None
    password_task: Literal['change','forgotten','uncertain'] | None
    clarification_question: str | None = Field(default=None, max_length=300)

OUTCOMES = {
    'check': {'check_positive','check_negative','unknown','not_performed','resolved'},
    'information': {'information_reported','information_unavailable','not_performed','resolved'},
    'remediation': {'resolved','not_resolved','unknown','not_performed'},
}

async def interpret_turn(rag, classifier, safe, baseline, case, history, *, cache=None):
    started = time.monotonic()
    usage = {}
    cache_hit = False
    pending = next((a for a in case.actions if a.status == 'suggested'), None)
    def finish(reason, classification, outcome=None, password=None):
        rates = (getattr(rag.settings, 'semantic_input_usd_per_million', None), getattr(rag.settings, 'semantic_output_usd_per_million', None))
        counts = (usage.get('input_tokens'), usage.get('output_tokens'))
        cost = sum(a*b for a,b in zip(rates,counts))/1_000_000 if all(x is not None for x in (*rates,*counts)) else None
        logging.getLogger('uvicorn.error').info('request_id=%s semantic reason=%s elapsed_ms=%d input_tokens=%s output_tokens=%s estimated_generation_usd=%s', request_id.get(), reason, (time.monotonic()-started)*1000, *counts, cost)
        return classification.model_copy(update={'generation_reason':reason}), outcome, password
    if safe.flags:
        return finish('semantic_safety_blocked', baseline)
    # Explicit information reports are evidence, not inferred intent. Preserve
    # them even when the model would be uncertain; never apply to other steps.
    if pending and pending.action_type == 'information':
        outcome = interpret_pending(pending, safe.text)
        pair = (case.category, case.subcategory)
        if outcome in {'information_reported', 'information_unavailable'} and pair in classifier.pairs:
            return finish('semantic_explicit_information', Classification(domain='it_support', category=pair[0], subcategory=pair[1], intent='provide_details', confidence=1, priority=case.priority, method='rules'), outcome)
    mode = rag.settings.semantic_mode
    if pending and mode in {'BALANCED', 'FALLBACK'}:
        outcome = interpret_pending(pending, safe.text)
        pair = (case.category, case.subcategory)
        if outcome in OUTCOMES.get(pending.action_type, set()) and pair in classifier.pairs:
            return finish('semantic_local_action', Classification(domain='it_support', category=pair[0], subcategory=pair[1], intent='provide_details', confidence=1, priority=case.priority, method='rules'), outcome)
    if mode == 'FALLBACK' or not rag.settings.generation_enabled:
        if (baseline.category, baseline.subcategory) == ('ACCESS','PASSWORD') and not pending:
            baseline = baseline.model_copy(update={'subcategory':None,'needs_clarification':True,'clarification_question':'Вы знаете текущий пароль или требуется восстановление?'})
        return finish('semantic_disabled', baseline)
    payload = {'query':safe.text,'history':list(history), 'category':case.category,
               'subcategory':case.subcategory, 'local_hint':baseline.model_dump(include={'category','subcategory','intent'}),
               'current_action':pending.model_dump(include={'action_id','instruction','action_type'}) if pending else None,
               'allowed_outcomes':sorted(OUTCOMES.get(pending.action_type,set())) if pending else []}
    cache_key = None
    if cache is not None and mode == 'BALANCED' and pending:
        cache_key = cache.key(payload, case.session_id if hasattr(case, 'session_id') else None)
        hit = cache.get(cache_key)
        if hit is not None:
            raw, _ = hit
            cache_hit = True
            usage = {'input_tokens': 0, 'output_tokens': 0}
        else:
            raw = None
    else:
        raw = None
    if not pending:
        try:
            payload['knowledge_context'] = await rag.semantic_context(safe.text)
        except RagError:
            payload['knowledge_context'] = []
            logging.getLogger('uvicorn.error').info('request_id=%s semantic retrieval=unavailable', request_id.get())
    try:
        if raw is None:
            raw, usage = await rag.generate_classification(payload, profile='it_service_desk_semantic')
        c = SemanticCandidate.model_validate(raw)
    except (RagError, ValidationError):
        if (baseline.category, baseline.subcategory) == ('ACCESS','PASSWORD') and not pending:
            baseline = baseline.model_copy(update={'subcategory':None,'needs_clarification':True,'clarification_question':'Вы знаете текущий пароль или требуется восстановление?'})
        return finish('semantic_unavailable', baseline)
    # Ambiguity must not silently become a locally guessed success.
    uncertain = Classification(domain='uncertain', confidence=c.confidence, method='llm', needs_clarification=True,
        clarification_question='Уточните задачу или результат текущего действия.', generation_usage=usage)
    threshold = rag.settings.generation_confidence_threshold
    pair = (c.category, c.subcategory)
    categories = {p[0] for p in classifier.pairs}
    # A new task is not evidence about the pending action. Keep the active
    # case intact and let the decision layer offer a separate request.
    if (case.category and c.confidence >= threshold and c.domain == 'it_support'
            and c.relation == 'new_issue' and c.outcome is None
            and c.category in categories and (c.category != case.category
                or (case.subcategory and c.subcategory and c.subcategory != case.subcategory)
                or pending is not None)):
        return finish('semantic_new_issue_pending', Classification(domain='it_support',
            category=c.category, subcategory=c.subcategory if pair in classifier.pairs else None,
            intent=c.intent, confidence=c.confidence, method='llm',
            needs_clarification=c.needs_clarification, generation_usage=usage))
    # Reconcile explicit check evidence only after semantic relation validation.
    # A working resource is not proof that the original incident is resolved.
    if (pending and c.confidence >= threshold and c.domain == 'it_support'
            and c.relation == 'current_action' and pending.action_type == 'check'
            and '?' not in safe.text):
        explicit = interpret_pending(pending, safe.text)
        if explicit in {'check_positive','check_negative'} and (
                c.outcome not in OUTCOMES['check'] or c.outcome == 'resolved'):
            logging.getLogger('uvicorn.error').info(
                'request_id=%s semantic outcome_reconciled action_type=check proposed=%s accepted=%s',
                request_id.get(), c.outcome, explicit)
            c = c.model_copy(update={'outcome':explicit,'needs_clarification':False})
    # Classification certainty and missing diagnostic details are independent.
    if (c.confidence >= threshold and c.domain == 'it_support' and c.category in categories
            and c.outcome is None and c.relation in {'new_issue','current_issue'}
            and not pending):
        password_known = pair == ('ACCESS','PASSWORD') and c.password_task in {'change','forgotten'}
        if pair in classifier.pairs and (password_known or not c.needs_clarification) and (pair != ('ACCESS','PASSWORD') or password_known):
            return finish('semantic_classification_accepted', Classification(domain='it_support',category=pair[0],subcategory=pair[1],intent=c.intent,priority=classifier.pairs[pair],confidence=c.confidence,method='llm',kb_available=pair in classifier.kb,generation_usage=usage), password=c.password_task if password_known else None)
        if c.needs_clarification or c.subcategory is None or pair == ('ACCESS','PASSWORD'):
            return finish('semantic_category_accepted', Classification(domain='it_support',category=c.category,intent=c.intent,confidence=c.confidence,method='llm',needs_clarification=True,generation_usage=usage))
    if c.confidence < rag.settings.generation_confidence_threshold or c.needs_clarification or c.domain == 'uncertain':
        logging.getLogger('uvicorn.error').info(
            'request_id=%s semantic uncertainty confidence=%.3f threshold=%.3f needs_clarification=%s domain=%s relation=%s local_category=%s local_subcategory=%s',
            request_id.get(), c.confidence, rag.settings.generation_confidence_threshold,
            c.needs_clarification, c.domain, c.relation, baseline.category, baseline.subcategory)
        # Never infer a successful action or override a conflicting domain.
        if (not pending and not case.subcategory and baseline.domain == 'it_support'
                and baseline.category and c.domain != 'out_of_scope'
                and c.category in (None, baseline.category)
                and c.subcategory in (None, baseline.subcategory)
                and c.outcome is None and c.relation in {'new_issue','current_issue','uncertain'}):
            local = baseline.model_copy(update={'generation_usage':usage})
            pair = (local.category, local.subcategory)
            if pair == ('ACCESS','PASSWORD'):
                local = local.model_copy(update={'subcategory':None,'needs_clarification':True,
                    'clarification_question':'Вы знаете текущий пароль или требуется восстановление?'})
            elif pair in classifier.pairs and not local.needs_clarification:
                return finish('semantic_uncertain_local_pair', local)
            if local.subcategory is None:
                return finish('semantic_uncertain_local_category', local)
        return finish('semantic_uncertain', uncertain)
    if pending and c.relation == 'current_action':
        if c.domain != 'it_support' or c.outcome not in OUTCOMES.get(pending.action_type,set()) or '?' in safe.text:
            logging.getLogger('uvicorn.error').info('request_id=%s semantic invalid_outcome action_type=%s proposed=%s relation=%s', request_id.get(), pending.action_type, c.outcome, c.relation)
            return finish('semantic_invalid_outcome', uncertain)
        pair = (case.category,case.subcategory)
        if pair not in classifier.pairs:
            return finish('semantic_invalid_pair', uncertain)
        if cache_key is not None:
            cache.put(cache_key, (c.model_dump(), {}))
        return finish('semantic_cache_hit' if cache_hit else 'semantic_action_accepted', Classification(domain='it_support',category=pair[0],subcategory=pair[1],
            intent='provide_details',priority=case.priority,confidence=c.confidence,method='llm',kb_available=pair in classifier.kb,generation_usage=usage), c.outcome)
    if c.domain == 'out_of_scope' and not pending and c.category is None and c.subcategory is None:
        return finish('semantic_out_of_scope', Classification(domain='out_of_scope',confidence=c.confidence,method='llm',generation_usage=usage))
    pair = (c.category,c.subcategory)
    if c.domain != 'it_support' or pair not in classifier.pairs or c.outcome is not None:
        return finish('semantic_invalid_pair', uncertain)
    if pending and c.relation != 'new_issue':
        return finish('semantic_pending_uncertain', uncertain)
    if pair == ('ACCESS','PASSWORD') and c.password_task not in {'change','forgotten'}:
        return finish('semantic_password_uncertain', uncertain)
    return finish('semantic_classification_accepted', Classification(domain='it_support',category=pair[0],subcategory=pair[1],
        intent=c.intent,priority=classifier.pairs[pair],confidence=c.confidence,method='llm',kb_available=pair in classifier.kb,generation_usage=usage), password=c.password_task if pair == ('ACCESS','PASSWORD') else None)
