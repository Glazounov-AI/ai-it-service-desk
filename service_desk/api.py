from .procedures import render_procedure
from .performance import db_call, monitor_loop, HttpTiming
from .access_control import load_credentials, authenticate
from .observability import install
from .ticket_draft import TicketDraft
import asyncio
import os
from .operator_auth import OperatorAuth, COOKIE as OP_COOKIE, TTL as OP_TTL
from pydantic import BaseModel, Field
from .public_access import PublicAccess, COOKIE
from .registered_tickets import Tickets
from .diagnostic_case import DiagnosticCase
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from fastapi.exceptions import RequestValidationError
from .safety import SafetyFilter
from .classification.classifier import Classifier
from .consultation import ConsultationService
from .storage import SQLiteRepository, SessionError
from .sessions import SessionService
from .config import Settings
from .models import ConsultationRequest, RagResponse, SessionCreate, SessionResponse, MessageResponse
from .rag_client import RagClient, RagError


def create_app(settings: Settings | None = None, transport=None):
    @asynccontextmanager
    async def lifespan(app):
        config = settings or Settings.from_env()
        app.state.credentials = load_credentials(config.users_file)
        if config.generation_enabled and not config.generation_key.get_secret_value():
            raise ValueError("Generation key required")
        async with httpx.AsyncClient(timeout=config.rag_timeout, transport=transport,
                                     follow_redirects=False, trust_env=False) as client:
            app.state.rag = RagClient(client, config)
            app.state.consultation = ConsultationService(app.state.rag, SafetyFilter(), Classifier())
            app.state.sessions = SessionService(SQLiteRepository(config.db_path), app.state.rag, app.state.consultation)
            app.state.tickets = Tickets(app.state.sessions.repository)
            app.state.operator = OperatorAuth(app.state.sessions.repository)
            app.state.public = PublicAccess(app.state.sessions.repository) if os.getenv("SERVICE_DESK_PUBLIC_ACCESS", "false").lower()=="true" else None
            if app.state.public and not os.getenv("SERVICE_DESK_PUBLIC_ORIGIN", "").startswith("https://"):
                raise RuntimeError("Public access requires HTTPS origin")
            if app.state.public and app.state.credentials is None:
                raise RuntimeError("Public access requires configured service credentials")
            app.state.public_busy = set()
            async with monitor_loop():
                yield

    app = FastAPI(title='AI IT Service Desk', version='1.1.0', lifespan=lifespan)

    @app.middleware("http")
    async def access_control(request, call_next):
        credentials = getattr(request.app.state, "credentials", None)
        path = request.url.path
        if credentials is not None and (path == "/consult" or path == "/sessions" or path.startswith("/sessions/") or path == "/identity" or path == "/procedures" or path.startswith("/procedures/")):
            header = request.headers.get("Authorization", "")
            identity = authenticate(credentials, header[7:] if header.startswith("Bearer ") else "")
            public = request.app.state.public
            if identity is None and public and not header and path != "/consult":
                owner = await db_call(public.identify, request.cookies.get(COOKIE))
                if owner:
                    if request.method not in {"GET", "HEAD"} and request.headers.get("origin") != os.getenv("SERVICE_DESK_PUBLIC_ORIGIN"):
                        return JSONResponse(status_code=403, content={"detail":"Origin rejected"})
                    identity = (owner, {})
                    request.state.public_owner = owner
            if identity is None:
                return JSONResponse(status_code=401, content={"detail": "Authentication required"}, headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"})
            request.state.user_id = identity[0]
            if path.startswith("/sessions/"):
                session_id = path.split("/")[2]
                try:
                    owner = (await db_call(request.app.state.sessions.repository.get, session_id))["user_id"]
                except SessionError:
                    owner = None
                if owner != identity[0]:
                    return JSONResponse(status_code=404, content={"detail": "Session not found"}, headers={"Cache-Control": "no-store"})
        owner = getattr(request.state, "public_owner", None)
        if owner and request.method == "POST":
            public = request.app.state.public
            try:
                if path == "/sessions":
                    await db_call(public.limit, owner, "cases", 86400, 10)
                elif path.endswith("/messages") or path.endswith("/ticket/action"):
                    await db_call(public.limit, owner, "minute", 60, 10)
                    await db_call(public.limit, owner, "day", 86400, 100)
                    if path.endswith("/messages"):
                        await db_call(public.limit, "global", "global_ai", 60, 60)
            except SessionError as exc:
                return JSONResponse(status_code=exc.status, content={"detail":str(exc)})
            if owner in request.app.state.public_busy:
                return JSONResponse(status_code=409, content={"detail":"Request in progress"})
            request.app.state.public_busy.add(owner)
            try:
                response = await call_next(request)
            finally:
                request.app.state.public_busy.discard(owner)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    # Register tracing last so it wraps early access-control responses.
    install(app)
    app.add_middleware(HttpTiming)

    @app.post("/public/bootstrap")
    async def bootstrap(request: Request):
        public = request.app.state.public
        if not public: raise HTTPException(404)
        if not os.getenv("SERVICE_DESK_PUBLIC_ORIGIN") or request.headers.get("origin") != os.getenv("SERVICE_DESK_PUBLIC_ORIGIN"):
            raise HTTPException(403)
        owner = await db_call(public.identify, request.cookies.get(COOKIE))
        token = None
        if not owner:
            token, owner = await db_call(public.issue, request.client.host)
        response = JSONResponse({"sessions":await db_call(public.history,owner)})
        if token: response.set_cookie(COOKIE,token,max_age=604800,httponly=True,secure=True,samesite="strict")
        return response

    @app.post("/public/logout")
    async def public_logout(request: Request):
        public = request.app.state.public
        if not public: raise HTTPException(404)
        if request.headers.get("origin") != os.getenv("SERVICE_DESK_PUBLIC_ORIGIN"):
            raise HTTPException(403)
        await db_call(public.revoke, request.cookies.get(COOKIE))
        response = JSONResponse({"ok": True})
        response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
        return response

    class OperatorUpdate(BaseModel):
        status: str
        note: str = Field(default="",max_length=2000)
        request_id: str | None = Field(default=None,max_length=100)

    class OperatorLogin(BaseModel):
        password: str = Field(min_length=1, max_length=512)

    class OperatorPasswordChange(BaseModel):
        current: str = Field(min_length=1, max_length=512)
        new: str = Field(min_length=1, max_length=512)

    def operator_origin(request):
        expected = os.getenv("SERVICE_DESK_OPERATOR_ORIGIN") or os.getenv("SERVICE_DESK_PUBLIC_ORIGIN") or str(request.base_url).rstrip('/')
        if not expected.startswith('https://') or request.headers.get('origin') != expected:
            raise HTTPException(403, "Origin rejected")

    async def operator_auth(request):
        if request.method == 'POST': operator_origin(request)
        if not await db_call(request.app.state.operator.identify, request.cookies.get(OP_COOKIE)):
            raise HTTPException(401, "Operator authentication required")

    @app.post('/operator/login')
    async def operator_login(body: OperatorLogin, request: Request):
        operator_origin(request)
        token = await db_call(request.app.state.operator.login, body.password, request.client.host if request.client else "unknown")
        response = JSONResponse({'ok': True})
        response.set_cookie(OP_COOKIE, token, max_age=OP_TTL, httponly=True, secure=True, samesite='strict', path='/operator')
        return response

    @app.post('/operator/logout')
    async def operator_logout(request: Request):
        operator_origin(request)
        await db_call(request.app.state.operator.revoke, request.cookies.get(OP_COOKIE))
        response = JSONResponse({'ok': True})
        response.delete_cookie(OP_COOKIE, path='/operator', secure=True, httponly=True, samesite='strict')
        return response

    @app.post("/operator/password")
    async def operator_password(body: OperatorPasswordChange, request: Request):
        await operator_auth(request)
        await db_call(request.app.state.operator.change_password, request.cookies.get(OP_COOKIE), body.current, body.new)
        response = JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})
        response.delete_cookie(OP_COOKIE, path="/operator", secure=True, httponly=True, samesite="strict")
        return response

    @app.get("/operator/tickets")
    async def operator_list(request: Request):
        await operator_auth(request)
        return await db_call(request.app.state.tickets.listing)

    @app.get("/operator/tickets/{sid}")
    async def operator_detail(sid: str, request: Request):
        await operator_auth(request)
        return await db_call(request.app.state.tickets.detail,sid)

    @app.post("/operator/tickets/{sid}")
    async def operator_update(sid: str, body: OperatorUpdate, request: Request):
        await operator_auth(request)
        safety=request.app.state.consultation.safety
        if safety.inspect(body.note).flags: raise HTTPException(422,"Unsafe note")
        return await db_call(request.app.state.tickets.update,sid,body.status,body.note,"operator",body.request_id)

    @app.get("/operator", include_in_schema=False)
    async def operator_ui():
        return FileResponse(Path(__file__).resolve().parent / "web" / "operator.html")

    @app.get("/identity")
    async def identity(request: Request):
        return {"user_id": getattr(request.state, "user_id", "local-web"), "auth_required": request.app.state.credentials is not None}

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return JSONResponse(status_code=422, content={'detail': 'Invalid request'})

    @app.get('/health')
    async def health():
        return {'status': 'ok', 'service': 'ai-it-service-desk'}

    @app.get('/procedures/{article_id}', response_model=RagResponse)
    async def procedure(article_id: str, request: Request):
        service = request.app.state.consultation
        if not service.rag.settings.local_procedures:
            raise HTTPException(status_code=404, detail="Procedure not found")
        article = next((a for a in service.articles.values() if a['article_id'] == article_id), None)
        if article is None:
            raise HTTPException(status_code=404, detail="Procedure not found")
        return render_procedure(article)

    @app.post('/consult', response_model=RagResponse)
    async def consult(body: ConsultationRequest, request: Request):
        try:
            service = request.app.state.consultation
            async with asyncio.timeout(28):
                safe, classification = service.prepare(body.query)
                classification = await service.classify(safe, classification)
                return await service.execute(safe, classification)
        except TimeoutError:
            raise HTTPException(status_code=504, detail="Превышено общее время ожидания") from None
        except RagError as exc:
            raise HTTPException(status_code=exc.status, detail=str(exc)) from None

    @app.exception_handler(SessionError)
    async def session_error(request, exc):
        return JSONResponse(status_code=exc.status, content={'detail': str(exc)})

    @app.post('/sessions', response_model=SessionResponse, status_code=201)
    async def create_session(body: SessionCreate, request: Request):
        user_id = getattr(request.state, "user_id", body.user_id)
        if request.app.state.consultation.safety.inspect(user_id).flags:
            raise HTTPException(status_code=422, detail='Invalid user identifier')
        return await db_call(request.app.state.sessions.repository.create, user_id)

    @app.get('/sessions/{session_id}', response_model=SessionResponse)
    async def get_session(session_id: str, request: Request):
        return await db_call(request.app.state.sessions.repository.get, session_id)

    @app.get('/sessions/{session_id}/diagnostic-case', response_model=DiagnosticCase)
    async def diagnostic_case(session_id: str, request: Request):
        return await db_call(request.app.state.sessions.repository.get_case, session_id)

    @app.get('/sessions/{session_id}/ticket-draft', response_model=TicketDraft)
    async def get_ticket_draft(session_id: str, request: Request):
        return await db_call(request.app.state.sessions.repository.get_ticket_draft, session_id)

    @app.post('/sessions/{session_id}/ticket-draft', response_model=TicketDraft)
    async def ensure_ticket_draft(session_id: str, request: Request):
        service = request.app.state.sessions
        with service.exclusive(session_id):
            return await db_call(service.repository.ensure_ticket_draft, session_id)

    @app.get('/sessions/{session_id}/ticket')
    async def registered_ticket(session_id: str, request: Request):
        return await db_call(request.app.state.tickets.get,session_id)

    @app.post('/sessions/{session_id}/ticket')
    async def register_ticket(session_id: str, request: Request):
        return await db_call(request.app.state.tickets.register,session_id)

    @app.post('/sessions/{session_id}/ticket/action')
    async def client_ticket_action(session_id: str, body: OperatorUpdate, request: Request):
        if request.app.state.consultation.safety.inspect(body.note).flags:
            raise HTTPException(422,"Сообщение содержит запрещённые данные")
        return await db_call(request.app.state.tickets.update,session_id,body.status,body.note,"client",body.request_id)

    @app.get('/sessions/{session_id}/messages', response_model=list[MessageResponse])
    async def messages(session_id: str, request: Request):
        return await db_call(request.app.state.sessions.repository.messages, session_id)

    @app.post('/sessions/{session_id}/messages', response_model=RagResponse)
    async def send_message(session_id: str, body: ConsultationRequest, request: Request):
        try:
            return await request.app.state.sessions.consult(session_id, body.query)
        except RagError as exc:
            raise HTTPException(status_code=exc.status, detail=str(exc)) from None

    @app.post('/sessions/{session_id}/close', response_model=SessionResponse)
    async def close_session(session_id: str, request: Request):
        service = request.app.state.sessions
        with service.exclusive(session_id):
            return await db_call(service.repository.transition, session_id, "closed")

    web_dir = Path(__file__).resolve().parent / "web"
    app.mount("/ui-assets", StaticFiles(directory=web_dir), name="ui-assets")

    @app.get("/", include_in_schema=False)
    async def web_ui():
        return FileResponse(web_dir / "index.html", headers={"Cache-Control": "no-store"})

    return app


app = create_app()
