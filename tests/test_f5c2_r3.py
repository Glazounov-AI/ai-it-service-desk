from service_desk.storage import SQLiteRepository
from service_desk.classification.classifier import Classifier

def test_snapshot(tmp_path):
    repo = SQLiteRepository(tmp_path / 'test.db')
    s = repo.create('alice')
    session, case, history = repo.turn_snapshot(s['id'])
    assert session == s and case.session_id == s['id'] and history == []
    repo.append(s['id'], 'user', 'test')
    assert repo.turn_snapshot(s['id'])[2] == [{'role':'user','content':'test'}]

def test_explicit_outlook():
    c = Classifier().classify('Outlook зависает на заставке')
    assert c.subcategory == 'OUTLOOK_START' and not c.needs_clarification
