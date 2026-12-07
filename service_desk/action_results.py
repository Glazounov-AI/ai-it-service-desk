"""Conservative typed results for the current trusted KB instructions."""
import re

# Ordered types correspond to the versioned CSV instructions.
TYPES = {
 'KB-001': 'rrrrr', 'KB-002': 'cci', 'KB-003': 'crc',
 'KB-004': 'ccrr', 'KB-005': 'crc', 'KB-006': 'crcr',
 'KB-007': 'rrr', 'KB-008': 'cccr', 'KB-009': 'crrr',
 'KB-010': 'cri', 'KB-011': 'ccri', 'KB-012': 'crc',
 'KB-013': 'cccrr', 'KB-014': 'ccrr', 'KB-015': 'ccrc',
 'KB-016': 'cccrri',
}

def kind(article, instruction):
    steps = [x.strip() for x in article['user_actions'].split('|') if x.strip()]
    return {'c':'check','r':'remediation','i':'information'}[TYPES[article['article_id']][steps.index(instruction)]]


def interpret(action_type, text):
    q = text.casefold().strip(' .!?')
    if q in {'проблема устранена','всё заработало','все заработало','теперь работает'}:
        return 'resolved'
    if action_type == 'remediation' and q in {'помогло', 'сработало'}:
        return 'resolved'
    if action_type == 'information':
        if q in {'не отображается','нет ошибки','ошибки нет','не знаю','не могу определить','нет информации','не отображаются','не помогло','ничего не изменилось','выполнил','выполнила','сделал','сделала'}:
            return 'information_unavailable'
        if re.fullmatch(r'(?:текст ошибки|код ошибки|ошибка|код|ресурс|ресурсы|индикация|сообщение об ошибке)\s*[:—-]\s*\S.*', q) or re.fullmatch(r'(?:ошибка\s+)?(?:0x[0-9a-f]+|\d{3,5})',q):
            return 'information_reported'
        return None
    if q in {'не помогло','ничего не изменилось','переподключился, но ничего не изменилось'}:
        return 'not_resolved'
    if q in {'выполнил','выполнила','сделал','сделала'}:
        return 'unknown'
    if action_type == 'check':
        if q in {'да','есть','доступен','доступна','работает','включён','включен','подключён','подключен','connected'}:
            return 'check_positive'
        if q in {'нет','не работает','недоступен','недоступна','не подключен','не подключён','не включен','не включён','не отображается'}:
            return 'check_negative'
    return None


def interpret_pending(action, text):
    """Recognize explicit evidence only for the outstanding instruction."""
    if "?" in text:
        return None
    q = text.casefold().strip(' .!?')
    instruction = action.instruction.casefold()
    if 'запущен ли vpn-клиент' in instruction:
        if re.fullmatch(r'(?:vpn-клиент )?запущен(?:,? но (?:не устанавливается соединение|не подключается))?', q):
            return 'check_positive'
        if re.fullmatch(r'(?:vpn-клиент )?не запущен', q):
            return 'check_negative'
    if 'повторно подключить vpn' in instruction and re.fullmatch(r'переподключил(?:а|ся|ась)?(?: vpn)?,? (?:но )?(?:не помогло|ничего не изменилось|проблема осталась)', q):
        return 'not_resolved'
    if 'состояние connected' in instruction and re.fullmatch(r'vpn показывает connected', q):
        return 'check_positive'
    if 'другому корпоративному ресурсу' in instruction and re.fullmatch(r'другой корпоративный ресурс (?:тоже )?недоступен', q):
        return 'check_negative'
    if 'какие именно ресурсы' in instruction and re.fullmatch(r'недоступны корпоративный портал и файловый сервер', q):
        return 'information_reported'
    if q.startswith('переподключился') and 'повторно подключить vpn' not in instruction:
        return None
    result = _natural_result(action, text)
    return result if result is not None else interpret(action.action_type, text)

# Explicit past-tense reports, bound to the outstanding instruction. Full matches
# deliberately exclude questions, future plans, quotations and unrelated actions.
_ACTION_REPORTS = (
    (r'закрыть все процессы outlook', r'закрыл[а]? (?:все )?процессы outlook'),
    (r'(?:повторно запустить|перезапустить) outlook', r'(?:повторно запустил[а]?|перезапустил[а]?) outlook'),
    (r'перезагрузить компьютер', r'перезагрузил[а]? компьютер'),
    (r'повторно запустить vpn-клиент', r'(?:повторно запустил[а]?|перезапустил[а]?) vpn-клиент'),
    (r'повторно подключить vpn', r'переподключил[а]? vpn|переподключил(?:ся|ась)'),
    (r'переподключить кабель', r'переподключил[а]? (?:сетевой )?кабель'),
    (r'повторить печать', r'повторил[а]? печать'),
    (r'отключить и снова включить wi-fi', r'выключил[а]? и снова включил[а]? wi-fi'),
    (r'открыть приложение authenticator', r'открыл[а]? (?:приложение )?authenticator'),
)


def _natural_result(action, text):
    q = re.sub(r'\s+', ' ', text.casefold().replace('ё', 'е').strip())
    if '?' in q:
        return None
    q = q.rstrip('.! ')
    q = re.sub(r'^я ', '', q)
    if re.fullmatch(r'(?:еще не пробовал[а]?|еще не выполнил[а]?|не смог(?:ла)? выполнить(?: (?:это|действие|этот шаг))?|не выполнил[а]?|не удалось выполнить)(?:[,.; —–-]+не помогло)?', q):
        return 'not_performed'
    if action.action_type == 'remediation':
        reports = [r'(?:выполнил[а]?|сделал[а]?)(?: (?:это|действие|этот шаг))?']
        reports += [report for instruction, report in _ACTION_REPORTS
                    if re.search(instruction, action.instruction.casefold())]
        for report in reports:
            match = re.fullmatch(rf'(?:{report})(?:[,.; —–-]+(?:но )?(?P<result>это не помогло|не помогло|ничего не изменилось|проблема осталась|проблема сохраняется|все заработало|проблема устранена|теперь работает|помогло))?', q)
            if match:
                result = match.group('result')
                if result is None:
                    return 'unknown'
                return 'resolved' if result in {'все заработало','проблема устранена','теперь работает','помогло'} else 'not_resolved'
    elif action.action_type == 'check':
        if re.fullmatch(r'проверил[а]?(?:[,.; —–-]+(?:и )?)(?:да|есть|доступен|доступна|работает|включен|подключен)', q):
            return 'check_positive'
        if re.fullmatch(r'проверил[а]?(?:[,.; —–-]+(?:и )?)(?:нет|не работает|недоступен|недоступна|не подключен|не включен|не отображается)', q):
            return 'check_negative'
    elif action.action_type == 'information':
        if re.fullmatch(r'(?:проверил[а]?|посмотрел[а]?)[,.; —–-]+(?:ошибки нет|нет ошибки|не отображается|не могу определить)', q):
            return 'information_unavailable'
        match = re.fullmatch(r'(?:проверил[а]?|посмотрел[а]?)[,.; —–-]+(.+)', q)
        if match and interpret('information', match.group(1)) == 'information_reported':
            return 'information_reported'
    return None
