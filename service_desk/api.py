from .procedures import render_procedure
from .performance import db_call, monitor_loop, HttpTiming
from .access_control import load_credentials, authenticate
from .observability import install
from .ticket_draft import TicketDraft
import asyncio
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
            async with monitor_loop():
                yield

    app = FastAPI(title='AI IT Service Desk — development API', version='1.1.0.dev3', lifespan=lifespan)

    @app.middleware("http")
    async def access_control(request, call_next):
        credentials = getattr(request.app.state, "credentials", None)
        path = request.url.path
        if credentials is not None and (path == "/consult" or path == "/sessions" or path.startswith("/sessions/") or path == "/identity" or path == "/procedures" or path.startswith("/procedures/")):
            header = request.headers.get("Authorization", "")
            identity = authenticate(credentials, header[7:] if header.startswith("Bearer ") else "")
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
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    # Register tracing last so it wraps early access-control responses.
    install(app)
    app.add_middleware(HttpTiming)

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
