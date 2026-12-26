"""Conservative explicit retrospective evidence; no inferred completion."""
import re


def reported_steps(article, policy, pair, text):
    rules = policy.get('retrospective', {}).get('/'.join(pair))
    if not rules or '?' in text:
        return [], False
    q = re.sub(r'\s+', ' ', text.casefold().replace('ё', 'е')).strip()
    # Only affirmative past-tense clauses with an explicit persistent failure.
    # Reject uncertainty, negation of actions, quotation and conditional plans.
    if re.search(r'\b(?:возможно|наверное|если|якобы|не\s+(?:проверял[а]?|проверил[а]?|переподключал[а]?|переподключил[а]?|отключал[а]?))\b|[«»"“”]', q):
        return [], False
    if not re.search(r'\b(?:не помогло|проблема осталась|проблема сохраняется|ничего не изменилось)\b', q):
        return [], False
    steps = [x.strip() for x in article['user_actions'].split('|') if x.strip()]
    reports = []
    for rule in rules['steps']:
        matches = [step for step in steps if rule['instruction'].casefold() in step.casefold()]
        if len(matches) == 1 and re.search(rule['report'], q) and not re.search(r'\b(?:не|буду|хочу|надо|нужно)\s+(?:уже\s+)?(?:проверить|переподключить|проверил[а]?|переподключил[а]?)\b', q):
            reports.append((matches[0], 'not_resolved'))
    handoff = len(reports) == len(rules['steps']) and bool(re.search(rules['handoff'], q))
    return reports, handoff
