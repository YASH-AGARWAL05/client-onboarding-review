from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.actions_api import router as actions_router
from app.auth import (
    COOKIE_NAME,
    AuthContext,
    create_session,
    get_context,
    password_hash,
    require_client_write,
    require_csrf,
    require_reviewer_write,
)
from app.db import database_is_ready, get_db
from app.document_rules import validate_application
from app.documents_api import router as documents_router
from app.models import Application, AuditEvent, AuthSession, Decision, User
from app.product_api import router as product_router
from app.retrieval_api import router as retrieval_router
from app.schemas import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationPage,
    ApplicationUpdate,
    LoginIn,
    RequestChangesIn,
    SessionOut,
    TransitionIn,
    UserOut,
    ValidationOut,
)
from app.workflow import (
    check_version,
    scoped_application,
    transition,
    update_fields,
)


class HealthResponse(BaseModel):
    status: str
    database: str


app = FastAPI(title="Intake API", version="0.6.0")
app.include_router(documents_router)
app.include_router(retrieval_router)
app.include_router(actions_router)
app.include_router(product_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    try:
        database_is_ready()
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return HealthResponse(status="ok", database="connected")


@app.post("/auth/login", response_model=SessionOut)
def login(data: LoginIn, response: Response, db: Session = Depends(get_db)) -> SessionOut:
    user = db.scalar(select(User).where(User.email == data.email.strip().lower()))
    if user is None or not password_hash.verify(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    record = create_session(db, user, response)
    return SessionOut(user=UserOut.model_validate(user), csrf_token=record.csrf_token)


@app.get("/auth/me", response_model=SessionOut)
def me(context: AuthContext = Depends(get_context)) -> SessionOut:
    return SessionOut(user=UserOut.model_validate(context.user), csrf_token=context.session.csrf_token)


@app.post("/auth/logout", status_code=204)
def logout(response: Response, context: AuthContext = Depends(require_csrf), db: Session = Depends(get_db)) -> None:
    db.delete(db.get(AuthSession, context.session.id))
    db.commit()
    response.delete_cookie(COOKIE_NAME, path="/")


@app.get("/applications", response_model=ApplicationPage)
def list_applications(
    status: str | None = None, q: str | None = None,
    limit: int = Query(default=20, ge=1, le=100), offset: int = Query(default=0, ge=0),
    sort: Literal["updated", "company", "status"] = "updated", direction: Literal["asc", "desc"] = "desc",
    context: AuthContext = Depends(get_context), db: Session = Depends(get_db),
) -> ApplicationPage:
    base = select(Application).where(Application.workspace_id == context.user.workspace_id)
    if context.user.role == "client":
        base = base.where(Application.client_id == context.user.id)
    if status:
        base = base.where(Application.status == status)
    if q:
        term = f"%{q.strip()[:100]}%"
        base = base.where(or_(Application.company_name.ilike(term), Application.registration_number.ilike(term)))
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    column = {"updated": Application.updated_at, "company": Application.company_name, "status": Application.status}[sort]
    ordering = column.asc() if direction == "asc" else column.desc()
    items = db.scalars(base.order_by(ordering, Application.id).limit(limit).offset(offset)).all()
    return ApplicationPage(items=[ApplicationOut.model_validate(item) for item in items], total=total, limit=limit, offset=offset)


@app.post("/applications", response_model=ApplicationOut, status_code=201)
def create_application(data: ApplicationCreate, context: AuthContext = Depends(require_client_write), db: Session = Depends(get_db)) -> ApplicationOut:
    application = Application(workspace_id=context.user.workspace_id, client_id=context.user.id, **{key: value.strip() for key, value in data.model_dump().items()})
    db.add(application)
    db.flush()
    db.add(AuditEvent(workspace_id=application.workspace_id, application_id=application.id, actor_id=context.user.id, event_type="application.created"))
    db.commit()
    db.refresh(application)
    return ApplicationOut.model_validate(application)


@app.get("/applications/{application_id}", response_model=ApplicationOut)
def get_application(application_id: str, context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> ApplicationOut:
    return ApplicationOut.model_validate(scoped_application(db, application_id, context.user))


@app.get("/applications/{application_id}/validation", response_model=ValidationOut)
def get_validation(application_id: str, context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> ValidationOut:
    return validate_application(db, scoped_application(db, application_id, context.user))


@app.get("/applications/{application_id}/decisions")
def get_decisions(application_id: str, context: AuthContext = Depends(get_context), db: Session = Depends(get_db)) -> list[dict[str, str | None]]:
    scoped_application(db, application_id, context.user)
    rows = db.execute(select(Decision, User.display_name).join(User, User.id == Decision.actor_id).where(Decision.application_id == application_id).order_by(Decision.created_at.desc())).all()
    return [{"action": decision.action, "from_status": decision.from_status, "to_status": decision.to_status, "reason": decision.reason, "actor_name": name, "created_at": decision.created_at.isoformat()} for decision, name in rows]


@app.patch("/applications/{application_id}", response_model=ApplicationOut)
def edit_application(application_id: str, data: ApplicationUpdate, context: AuthContext = Depends(require_client_write), db: Session = Depends(get_db)) -> ApplicationOut:
    application = scoped_application(db, application_id, context.user, lock=True)
    check_version(application, data.expected_version)
    return ApplicationOut.model_validate(update_fields(db, application, data, context.user))


@app.post("/applications/{application_id}/submit", response_model=ApplicationOut)
def submit_application(application_id: str, data: TransitionIn, context: AuthContext = Depends(require_client_write), db: Session = Depends(get_db)) -> ApplicationOut:
    application = scoped_application(db, application_id, context.user, lock=True)
    check_version(application, data.expected_version)
    action = "submit" if application.status == "draft" else "resubmit"
    return ApplicationOut.model_validate(transition(db, application, context.user, action))


@app.post("/applications/{application_id}/begin-review", response_model=ApplicationOut)
def begin_review(application_id: str, data: TransitionIn, context: AuthContext = Depends(require_reviewer_write), db: Session = Depends(get_db)) -> ApplicationOut:
    application = scoped_application(db, application_id, context.user, lock=True)
    check_version(application, data.expected_version)
    return ApplicationOut.model_validate(transition(db, application, context.user, "begin_review"))


@app.post("/applications/{application_id}/request-changes", response_model=ApplicationOut)
def request_changes(application_id: str, data: RequestChangesIn, context: AuthContext = Depends(require_reviewer_write), db: Session = Depends(get_db)) -> ApplicationOut:
    application = scoped_application(db, application_id, context.user, lock=True)
    check_version(application, data.expected_version)
    return ApplicationOut.model_validate(transition(db, application, context.user, "request_changes", data.reason))


@app.post("/applications/{application_id}/approve", response_model=ApplicationOut)
def approve_application(application_id: str, data: TransitionIn, context: AuthContext = Depends(require_reviewer_write), db: Session = Depends(get_db)) -> ApplicationOut:
    application = scoped_application(db, application_id, context.user, lock=True)
    check_version(application, data.expected_version)
    return ApplicationOut.model_validate(transition(db, application, context.user, "approve"))
