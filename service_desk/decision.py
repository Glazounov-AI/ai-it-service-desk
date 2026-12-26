"""Conservative, opt-in session workflow; KB text is trusted local configuration."""
from .classification.fallback import unavailable_domain, NEUTRAL_QUESTION
import csv
import json
import re
from pathlib import Path
from .diagnostic_case import DiagnosticAction, observe
from .models import RagResponse
from .rag_client import RagError
from .action_results import kind, interpret_pending


class DecisionEngine:
    def __init__(self, root=Path(__file__).resolve().parents[1]):
        def rows(name):
            with (root/'knowledge-base'/name).open(encoding='utf-8-sig', newline='') as f:
                return list(csv.DictReader(f, delimiter=';'))
        self.policy = json.loads((root/'config'/'decision_policy.json').read_text(encoding='utf-8'))
        self.routes = {(r['category'],r['subcategory']):r for r in rows('routing-table.csv')}
        self.articles = {(r['category'],r['subcategory']):r for r in rows('it-knowledge-base.csv')}

    async def decide(self, case, mid, safe, classification, status, rag, *, semantic_outcome=None, password_task=None):
        text = safe.text
        def response(answer, upstream=None):
            data = upstream.model_dump() if upstream else dict(query=text, answer=answer, model='local-decision', from_cache=False, strategy='local')
            data.update(query=text, answer=answer, classification=classification.model_dump())
            return RagResponse.model_validate(data)
        if safe.flags or classification.domain == 'out_of_scope':
            return case, status, response('Не передавайте секретные данные и не обходите защиту.' if safe.flags else 'Я помогаю с корпоративной IT-поддержкой.')
        if status == 'escalation_required':
            return case, status, response('Обращение требует передачи в группу '+(case.support_group or 'Service Desk')+'.')
        if (rag.settings.semantic_quality and status in {'new','clarifying','awaiting_result'}
                and classification.generation_reason == 'semantic_new_issue_pending'):
            # Existing New Request UI creates a separate session after confirmation.
            # Do not consume a retry or attach the new issue as diagnostic evidence.
            return case, status, response('Вы задали новую задачу. Текущая диагностика не завершена. '
                'Чтобы перейти к новой задаче, начните новое обращение и повторите вопрос. '
                'Текущая диагностика будет прекращена без регистрации заявки. ' +
                ('Чтобы продолжить текущую диагностику, сообщите результат последней проверки.'
                 if status == 'awaiting_result' else 'Чтобы продолжить текущее обращение, уточните исходную проблему.'))
        previous = case
        # A conflicting category is not evidence about the existing case.
        if (rag.settings.semantic_quality and not case.actions and case.category
                and classification.category and classification.category != case.category
                and status in {'new','clarifying'}):
            return case, status, response('Уточните, относится ли сообщение к исходной проблеме. '
                'Для новой задачи начните отдельное обращение.')
        case = observe(case, mid, text, classification)
        case = case.model_copy(deep=True)
        # Preserve established issue on a follow-up; never infer a different issue from a short reply.
        if previous.subcategory and (classification.domain == 'uncertain' or classification.intent in {'report_failure','report_completed_step','confirm_resolution','provide_details'}):
            case.category, case.subcategory, case.priority = previous.category, previous.subcategory, previous.priority
        if previous.subcategory and (case.category, case.subcategory) != (previous.category, previous.subcategory):
            case = previous.model_copy(deep=True)
            pending = next((a for a in case.actions if a.status == 'suggested'), None)
            if rag.settings.semantic_quality and pending and status == 'awaiting_result':
                pending.unrecognized_replies += 1
                if pending.unrecognized_replies >= 2:
                    route = self.routes.get((case.category, case.subcategory), {})
                    case.support_group = route.get('support_group', 'Service Desk')
                    case.escalation_reason = 'Не удалось получить результат текущего действия.'
                    case.resolution = 'not_resolved'
                    case.missing_information = [pending.instruction]
                    return case, 'escalation_required', response('Необходима передача в группу '+case.support_group+'. '+case.escalation_reason)
            return case, status, response('Для новой проблемы создайте отдельное обращение. Уточните результат текущей диагностики.')
        if not previous.subcategory and (not rag.settings.semantic_quality or classification.method != 'llm'):
            for rule in self.policy['initial_hints']:
                if re.fullmatch(rule['pattern'], text.lower()):
                    case.category, case.subcategory = rule['category'], None
                    break
        pair = (case.category,case.subcategory)
        route = self.routes.get(pair)
        article = self.articles.get(pair)
        def escalate(reason):
            case.support_group = route['support_group'] if route else 'Service Desk'
            case.priority = route['default_priority'] if route else 'normal'
            case.escalation_reason = reason
            case.resolution = 'not_resolved'
            return case, 'escalation_required', response('Необходима передача в группу '+case.support_group+'. '+reason)
        if rag.settings.semantic_quality and not route:
            case.clarification_attempts += 1
            if case.clarification_attempts >= 2:
                case.category, case.subcategory = 'OTHER', 'UNKNOWN'
                route = self.routes.get(('OTHER','UNKNOWN'))
                if case.issue_summary is None:
                    case.issue_summary = text
                return escalate('Не удалось определить задачу после уточнения.')
        if not route:
            question = self.policy['clarification_questions'].get(case.category, classification.clarification_question or 'Уточните проблему и сообщение об ошибке.')
            if unavailable_domain(classification) and not case.category:
                question = NEUTRAL_QUESTION
            case.missing_information = [question]
            return case, 'clarifying' if status in {'new','clarifying'} else status, response(question)
        case.clarification_attempts = 0
        if password_task == 'forgotten' and not previous.actions:
            return escalate('Текущий пароль неизвестен; требуется утверждённая процедура восстановления или специалист.')
        case.missing_information = [a.instruction for a in case.actions if a.result == 'information_unavailable']
        case.priority = route['default_priority']
        if article:
            case.kb_article_ids = [article['article_id']]
        if pair == ('ACCESS', 'ACCOUNT_LOCKED') and article:
            return escalate('Убедитесь, что используется правильная учётная запись. Не выполняйте повторные попытки входа. Подготовьте имя учётной записи и описание ошибки. Разблокировка требует специалиста.')
        if pair == ('SOFTWARE', 'INSTALL_REQUEST') and article:
            return escalate('Если программы нет в корпоративном каталоге, не устанавливайте её из сторонних источников. Требуется согласование установки специалистом.')
        if pair == ('MFA', 'PHONE_REPLACED') and article:
            lower = text.casefold().strip(' .!')
            steps = [x.strip() for x in article['user_actions'].split('|')]
            yes = {'да', 'есть', 'есть резервный способ', 'резервный способ доступен'}
            no = {'нет', 'нет резервного способа', 'другого способа нет', 'резервный способ недоступен', 'не помогло', 'ничего не изменилось'}
            if not previous.actions:
                case.actions.append(DiagnosticAction(action_id=f"{article['article_id']}:1", instruction=steps[0], action_type='check'))
                return case, 'awaiting_result', response('Доступен ли другой ранее зарегистрированный резервный способ подтверждения MFA? Не передавайте коды.')
            pending = next((a for a in case.actions if a.status == 'suggested'), None)
            if semantic_outcome == 'resolved' or ((not rag.settings.semantic_quality or classification.method != 'llm') and (lower in {'всё заработало', 'все заработало', 'теперь работает', 'проблема устранена'} or (pending and pending.action_id == f"{article['article_id']}:2" and lower == 'да'))):
                if pending:
                    pending.status, pending.evidence_message_id, pending.result = 'completed', mid, 'resolved'
                case.resolution = 'resolved'
                return case, 'resolved', response('Вход восстановлен по вашему подтверждению.')
            if pending and (semantic_outcome in {'check_negative', 'not_resolved'} or ((not rag.settings.semantic_quality or classification.method != 'llm') and lower in no)):
                pending.status, pending.evidence_message_id, pending.result = 'completed', mid, 'check_negative' if pending.action_id == f"{article['article_id']}:1" else 'not_resolved'
                return escalate('Резервный способ MFA недоступен или вход не восстановлен; требуется специалист.')
            if pending and pending.action_id == f"{article['article_id']}:1" and (semantic_outcome == 'check_positive' or ((not rag.settings.semantic_quality or classification.method != 'llm') and lower in yes)):
                pending.status, pending.evidence_message_id, pending.result = 'completed', mid, 'check_positive'
                case.actions.append(DiagnosticAction(action_id=f"{article['article_id']}:2", instruction=steps[1], action_type='remediation'))
                return case, 'awaiting_result', response('Используйте ранее зарегистрированный резервный способ для входа. Не удаляйте существующие методы MFA. Удалось войти?')
            if pending:
                pending.unrecognized_replies += 1
                if pending.unrecognized_replies < 2:
                    return case, 'awaiting_result', response('Уточните: удалось войти?' if pending.action_id == f"{article['article_id']}:2" else 'Доступен ли резервный способ MFA?')
                case.missing_information.append(pending.instruction)
            return escalate('Результат проверки MFA не подтверждён; требуется специалист.')
        if pair == ('OTHER', 'UNKNOWN') and not article:
            return escalate('Подходящая инструкция отсутствует. Не изменяйте настройки без утверждённой процедуры.')
        if route['admin_action_required'] == 'yes' or route['user_can_self_resolve'] == 'no':
            return escalate('Требуется вмешательство специалиста.')
        if not article:
            return escalate('Подходящая инструкция отсутствует.')
        case.kb_article_ids = [article['article_id']]
        # Retrospective reports are conservative, configured per procedure.
        if not previous.actions and status in {'new','clarifying'}:
            from .retrospective import reported_steps
            reports, handoff = reported_steps(article, self.policy, pair, text)
            for instruction, outcome in reports:
                case.actions.append(DiagnosticAction(action_id=f"{article['article_id']}:{len(case.actions)+1}",
                    instruction=instruction, action_type=kind(article, instruction),
                    status='completed', evidence_message_id=mid, result=outcome))
            if handoff:
                case.issue_summary = text
                return escalate('Пользователь сообщил о выполнении основных проверок без устранения проблемы.')
        pending = next((a for a in case.actions if a.status == 'suggested'),None)
        # Only explicit, unambiguous confirmation of the outstanding action.
        if status == 'awaiting_result' and not pending and re.fullmatch(r'(проблема устранена|всё заработало|все заработало|теперь работает)[.! ]*', text.lower()):
            case.resolution = 'resolved'
            return case, 'resolved', response('Проблема устранена по вашему подтверждению.')
        if pending and status == 'awaiting_result':
            action_type = kind(article, pending.instruction)
            outcome = semantic_outcome if semantic_outcome is not None else (None if rag.settings.semantic_quality and classification.method == 'llm' else interpret_pending(pending.model_copy(update={'action_type': action_type}), text))
            if outcome == 'resolved':
                pending.status, pending.evidence_message_id, pending.result = 'completed', mid, 'resolved'
                case.resolution = 'resolved'
                return case,'resolved',response('Проблема устранена по вашему подтверждению.')
            if outcome == 'not_performed':
                pending.unrecognized_replies += 1
                if pending.unrecognized_replies >= 2:
                    case.missing_information.append(pending.instruction)
                    return escalate('Действие не выполнено; требуется помощь специалиста.')
                return case, status, response('Действие пока не выполнено. Если можете безопасно выполнить его, сообщите результат. Если не получается, сообщите об этом.')
            if outcome is None:
                # Count consecutive unrecognized replies to this same action.
                attempts = pending.unrecognized_replies + 1
                pending.unrecognized_replies = attempts
                if attempts >= 2:
                    case.missing_information.append(pending.instruction)
                    return escalate('Не удалось однозначно установить результат действия. Требуется уточнение специалистом.')
                hint = {'information':'Укажите «Текст ошибки: ...», «Ресурсы: ...» или «Не отображается».', 'check':'Ответьте «Да» или «Нет» либо опишите состояние.', 'remediation':'Ответьте «Выполнил», «Не помогло» или «Проблема устранена».'}[action_type]
                return case,status,response(pending.instruction+'. '+hint)
            pending.status = 'completed'
            pending.evidence_message_id = mid
            pending.result = outcome
            if outcome == 'information_unavailable':
                case.missing_information.append(pending.instruction)
        instructions = [x.strip() for x in article['user_actions'].split('|') if x.strip()]
        # VPN connection already reported: start with reconnect, then remaining checks.
        preferred = self.policy['preferred_step'].get('/'.join(pair))
        if preferred:
            instructions = sorted(instructions,key=lambda x: 0 if preferred in x else 1)
        done = {a.instruction for a in case.actions if a.status == 'completed'}
        next_step = next((x for x in instructions if x not in done),None)
        # Reuse an explicit earlier error-code report as historical evidence,
        # never as proof of the current error or successful remediation.
        if next_step and kind(article, next_step) == 'information' and 'код ошибки' in next_step.casefold():
            from .action_results import reported_error_code
            evidence = next((e for e in reversed(case.confirmed_facts) if reported_error_code(e.text)), None)
            if evidence:
                case.actions.append(DiagnosticAction(action_id=f"{article['article_id']}:{len(case.actions)+1}",
                    instruction=next_step, action_type='information', status='completed',
                    evidence_message_id=evidence.message_id, result='information_reported'))
                done.add(next_step)
                next_step = next((x for x in instructions if x not in done), None)
                if next_step is None:
                    return escalate('Код ошибки уже сообщён ранее; его актуальность после проверки не подтверждена. Допустимые действия исчерпаны.')
        if next_step is None:
            if case.actions and case.actions[-1].result in {'not_resolved','information_reported','information_unavailable','check_negative'}:
                return escalate('Допустимые действия исчерпаны, проблема сохраняется.')
            return escalate('Допустимые действия исчерпаны; устранение проблемы не подтверждено.')
        upstream = None
        if not previous.actions and getattr(rag.settings, "semantic_mode", "QUALITY") != "FALLBACK" and (rag.settings.semantic_quality or rag.settings.diagnostic_lookup != "local"):
            try:
                lookup = rag.retrieve if rag.settings.semantic_quality or rag.settings.diagnostic_lookup == "retrieve" else rag.query
                upstream = await lookup(article['title'], sources=[article['article_id']+'.md'])
            except RagError:
                if not rag.settings.semantic_quality:
                    return case,status,response('База знаний временно недоступна. Повторите запрос позже.')
                upstream = None
            if upstream is not None and not upstream.retrieved_sources:
                return escalate('Статья отсутствует в поисковом индексе.')
        case.actions.append(DiagnosticAction(action_id=f"{article['article_id']}:{len(case.actions)+1}",instruction=next_step, action_type=kind(article,next_step)))
        return case,'awaiting_result',response(next_step+'. Сообщите результат.',upstream)
