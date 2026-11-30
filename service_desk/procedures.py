"""Render approved local KB without model-generated instructions."""
from .models import RagResponse


def render_procedure(article, query=None):
    steps = [step.strip() for step in article['user_actions'].split('|') if step.strip()]
    answer = '\n'.join([
        article['title'], 'Действия пользователя:',
        *(f'{i}. {step}' for i, step in enumerate(steps, 1)),
        'Ожидаемый результат: ' + article['expected_result'],
        'Условие эскалации: ' + article['escalation_condition'],
        'При выполнении условия эскалации необходимо обратиться в группу: ' + article['support_group'],
        'Заявка автоматически не отправляется. Не передавайте секретные данные в чат.'
    ])
    return RagResponse(query=query or article['title'], answer=answer,
                       from_cache=False, model='local-procedure', strategy='local',
                       retrieved_sources=[{'source': article['article_id'] + '.md'}],
                       usage={'input_tokens': 0, 'output_tokens': 0, 'embedding_tokens': 0})
