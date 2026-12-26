import pytest
from service_desk.decision import DecisionEngine
from service_desk.retrospective import reported_steps

@pytest.mark.parametrize('text,count,handoff',[
 ('Я переподключил VPN, но проблема осталась.',1,False),
 ('Я проверила другой корпоративный ресурс и переподключила VPN — проблема сохраняется. Передайте обращение в поддержку.',2,True),
 ('Я не переподключил VPN, проблема осталась.',0,False),
 ('Возможно переподключил VPN, проблема осталась.',0,False),
 ('Если переподключил VPN, проблема осталась?',0,False),
 ('Я переподключил VPN, всё заработало.',0,False),
 ('Я переподключил VPN — не помогло. Подготовь данные для передачи в поддержку.',1,False),
 ('Я проверил другой корпоративный ресурс и переподключил VPN — проблема осталась.',2,False),
])
def test_retrospective(text,count,handoff):
    engine=DecisionEngine(); pair=('VPN','RESOURCE_ACCESS')
    article=dict(engine.articles[pair],article_id='RENAMED')
    reports, transfer=reported_steps(article,engine.policy,pair,text)
    assert len(reports)==count and transfer==handoff
    assert all(result=='not_resolved' for _,result in reports)

def test_missing_step_is_not_invented():
    engine=DecisionEngine(); pair=('VPN','RESOURCE_ACCESS')
    article=dict(engine.articles[pair],user_actions='Проверить интернет')
    assert reported_steps(article,engine.policy,pair,'Переподключил VPN, не помогло.')==([],False)
