import json
from .storage import SessionError, now

class Tickets:
    def __init__(self,repo):
        self.repo=repo
        with repo.connection(write=True) as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS registered_tickets(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT UNIQUE NOT NULL REFERENCES sessions(id), status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS ticket_events(id INTEGER PRIMARY KEY, ticket_id INTEGER REFERENCES registered_tickets(id), status TEXT NOT NULL, note TEXT NOT NULL, actor TEXT NOT NULL, created_at TEXT NOT NULL);""")
            db.execute("CREATE TABLE IF NOT EXISTS ticket_requests(ticket_id INTEGER NOT NULL REFERENCES registered_tickets(id), actor TEXT NOT NULL, request_id TEXT NOT NULL, PRIMARY KEY(ticket_id,actor,request_id))")
    def get(self,sid):
        with self.repo.connection() as db:
            row=db.execute("SELECT * FROM registered_tickets WHERE session_id=?",(sid,)).fetchone()
            if not row: raise SessionError(404,"Обращение не зарегистрировано")
            data = self.format(row)
            data['events'] = [dict(e) for e in db.execute("SELECT status,note,created_at,CASE WHEN actor='operator' THEN 'operator' ELSE 'client' END AS actor FROM ticket_events WHERE ticket_id=? ORDER BY id", (row['id'],))]
            return data
    def format(self,row):
        data=dict(row); data['number']=f"SD-{data['created_at'][:4]}-{data['id']:06d}"; return data
    def register(self,sid):
        with self.repo.connection(write=True) as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT * FROM registered_tickets WHERE session_id=?",(sid,)).fetchone()
            if row: return self.format(row)
            session=self.repo._get(db,sid)
            if session['status']!='ticket_draft_ready' or not db.execute("SELECT 1 FROM ticket_drafts WHERE session_id=?",(sid,)).fetchone(): raise SessionError(409,"Нет готового черновика")
            stamp=now(); cur=db.execute("INSERT INTO registered_tickets(session_id,status,created_at,updated_at) VALUES(?,'registered',?,?)",(sid,stamp,stamp))
            db.execute("INSERT INTO ticket_events(ticket_id,status,note,actor,created_at) VALUES(?,'registered','',?,?)",(cur.lastrowid,session['user_id'],stamp))
            return self.format(db.execute("SELECT * FROM registered_tickets WHERE id=?",(cur.lastrowid,)).fetchone())

    def listing(self):
        with self.repo.connection() as db:
            return [self.format(row) for row in db.execute("SELECT * FROM registered_tickets ORDER BY id DESC LIMIT 200")]
    def detail(self,sid):
        return {"ticket":self.get(sid),"draft":self.repo.get_ticket_draft(sid).model_dump(mode="json"),"diagnostic":self.repo.get_case(sid).model_dump(mode="json")}
    def update(self,sid,status,note,actor="operator",request_id=None):
        transitions={"registered":{"in_progress","resolved"},"in_progress":{"waiting_for_user","resolved"},"waiting_for_user":{"in_progress","resolved"},"resolved":{"in_progress"},"closed":set()}
        note=note.strip()
        with self.repo.connection(write=True) as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT * FROM registered_tickets WHERE session_id=?",(sid,)).fetchone()
            if not row: raise SessionError(404,"Обращение не найдено")
            old=row['status']; tid=row['id']
            duplicate=request_id and db.execute("SELECT 1 FROM ticket_requests WHERE ticket_id=? AND actor=? AND request_id=?",(tid,actor,request_id)).fetchone()
            if not duplicate:
                if old=='closed': raise SessionError(409,"Обращение закрыто")
                if actor=='client':
                    if status not in ('message','closed','reject'): raise SessionError(403,"Недопустимое действие клиента")
                    if status=='reject' and (old!='resolved' or not note): raise SessionError(409,"Укажите причину отклонения решения")
                    if status=='message' and not note: raise SessionError(422,"Введите сообщение")
                    status='in_progress' if status=='reject' or (status=='message' and old=='waiting_for_user') else old if status=='message' else status
                if status!=old and status!='closed' and status not in transitions[old]: raise SessionError(409,"Недопустимый переход статуса")
                if status!=old and status in ('waiting_for_user','resolved') and not note: raise SessionError(422,"Введите комментарий")
                if status!=old or note:
                    stamp=now()
                    db.execute("UPDATE registered_tickets SET status=?,updated_at=? WHERE id=?",(status,stamp,tid))
                    db.execute("INSERT INTO ticket_events(ticket_id,status,note,actor,created_at) VALUES(?,?,?,?,?)",(tid,status,note,actor,stamp))
                if request_id: db.execute("INSERT INTO ticket_requests VALUES(?,?,?)",(tid,actor,request_id))
        return self.get(sid)
