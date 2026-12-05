import csv
import io
import re
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session as DBSession

from app.config import settings
from app.db import get_db
from app.models import (
    AISystem,
    Assessment,
    AuditEvent,
    ComponentEvent,
    EvidenceRecord,
    Mitigation,
    Session,
    SystemComponent,
    User,
)
from app.questionnaire import DOMAINS, QUESTIONS, recommendation_for
from app.replay import reference_hash, score_change_attribution, snapshot_hash, snapshot_integrity
from app.schemas import (
    AnswersIn,
    EvidenceRecordIn,
    EvidenceReviewIn,
    LoginIn,
    MitigationIn,
    MitigationUpdate,
    SystemComponentIn,
    SystemIn,
    UserCreate,
)
from app.scoring import ANSWERS, FORMULA_VERSION, calculate, severity
from app.security import (
    COOKIE,
    current_user,
    hash_password,
    require_admin,
    start_session,
    token_digest,
    verify_password,
)


@asynccontextmanager
async def lifespan(_app):
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Content-Type"],
)
login_attempts: dict[str, deque[float]] = defaultdict(deque)


def audit(db, user, action, entity_type, entity_id, reason=""):
    db.add(
        AuditEvent(
            user_id=user.id if user else None,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            reason=reason[:2000],
        )
    )


def system_json(s):
    return {
        "id": s.id,
        "name": s.name,
        "purpose": s.purpose,
        "owner": s.owner,
        "business_unit": s.business_unit,
        "model_provider": s.model_provider,
        "data_categories": s.data_categories,
        "deployment_type": s.deployment_type,
        "user_population": s.user_population,
        "criticality": s.criticality,
        "archived": s.archived,
        "created_at": s.created_at.isoformat(),
    }


def assessment_json(a):
    return {
        "id": a.id,
        "system_id": a.system_id,
        "version": a.version,
        "status": a.status,
        "answers": a.answers or {},
        "impact": a.impact,
        "likelihood": a.likelihood,
        "result": a.result,
        "created_at": a.created_at.isoformat(),
        "updated_at": a.updated_at.isoformat(),
        "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
        "components_snapshot": a.components_snapshot or [],
        "replay_hash": a.replay_hash,
    }


def component_data(c):
    return {
        "id": c.id,
        "system_id": c.system_id,
        "name": c.name,
        "component_type": c.component_type,
        "description": c.description,
        "version_label": c.version_label,
        "provider": c.provider,
        "active": c.active,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat(),
    }


def evidence_state(e, today=None):
    today = today or datetime.now(timezone.utc).date()
    stale_reasons = []
    if e.valid_until and datetime.fromisoformat(e.valid_until).date() < today:
        stale_reasons.append("Expired")
    if e.component and e.reviewed_at and e.component.updated_at > e.reviewed_at:
        stale_reasons.append("Component changed after review")
    freshness = (
        "Stale" if stale_reasons else ("Current" if e.status == "Reviewed" else "Unreviewed")
    )
    return {
        "id": e.id,
        "system_id": e.system_id,
        "component_id": e.component_id,
        "question_id": e.question_id,
        "title": e.title,
        "source_type": e.source_type,
        "source_reference": e.source_reference,
        "captured_at": e.captured_at.isoformat(),
        "valid_until": e.valid_until,
        "status": e.status,
        "freshness": freshness,
        "stale_reasons": stale_reasons,
        "review_note": e.review_note,
        "reviewed_at": e.reviewed_at.isoformat() if e.reviewed_at else None,
        "created_at": e.created_at.isoformat(),
    }


def evidence_snapshot(db, assessment, submitted_at):
    evidence_ids = {
        evidence_id
        for answer in (assessment.answers or {}).values()
        if isinstance(answer, dict)
        for evidence_id in answer.get("evidence_ids", [])
    }
    if not evidence_ids:
        return []
    records = (
        db.query(EvidenceRecord)
        .filter(
            EvidenceRecord.id.in_(evidence_ids),
            EvidenceRecord.system_id == assessment.system_id,
        )
        .order_by(EvidenceRecord.id)
        .all()
    )
    snapshots = []
    for record in records:
        state = evidence_state(record, today=submitted_at.date())
        snapshots.append(
            {
                "id": record.id,
                "question_id": record.question_id,
                "component_id": record.component_id,
                "title": record.title,
                "source_reference_hash": reference_hash(record.source_reference),
                "status": record.status,
                "freshness": state["freshness"],
                "stale_reasons": state["stale_reasons"],
                "valid_until": record.valid_until,
                "reviewed_at": record.reviewed_at.isoformat() if record.reviewed_at else None,
            }
        )
    return snapshots


def assessment_replay_integrity(assessment):
    integrity = snapshot_integrity(assessment.replay_snapshot, assessment.replay_hash)
    if integrity != "verified":
        return integrity
    snapshot = assessment.replay_snapshot
    matches_saved_fields = (
        snapshot.get("assessment_id") == assessment.id
        and snapshot.get("system_id") == assessment.system_id
        and snapshot.get("assessment_version") == assessment.version
        and snapshot.get("answers") == (assessment.answers or {})
        and snapshot.get("impact") == assessment.impact
        and snapshot.get("likelihood") == assessment.likelihood
        and snapshot.get("result") == assessment.result
        and snapshot.get("components") == assessment.components_snapshot
    )
    return "verified" if matches_saved_fields else "mismatch"


def recalculate_residual(assessment, db):
    base = calculate(assessment.answers or {}, assessment.impact, assessment.likelihood)
    reduction_by_finding = defaultdict(float)
    findings_by_id = {question["id"]: question for question in QUESTIONS}
    for task in assessment.mitigations:
        if task.status != "Implemented" or not task.verified_at:
            continue
        q = findings_by_id.get(task.finding_id)
        if not q:
            continue
        ans = (assessment.answers or {}).get(task.finding_id, {})
        value = ANSWERS.get(ans.get("answer"), 0) if isinstance(ans, dict) else 0
        evidence_factor = (
            {"Reviewed": 1.0, "Provided-unverified": 1.1, "Not provided": 1.2}.get(
                ans.get("evidence_status", "Not provided"), 1.2
            )
            if isinstance(ans, dict)
            else 1.2
        )
        applicable_weight = sum(
            question["weight"]
            for question in QUESTIONS
            if question["domain"] == q["domain"]
            and isinstance((assessment.answers or {}).get(question["id"]), dict)
            and (assessment.answers or {})[question["id"]].get("answer") in ANSWERS
        )
        weighted_points = (
            100 * q["weight"] * min(1, value * evidence_factor) / applicable_weight
            if applicable_weight
            else 0
        )
        reduction_by_finding[task.finding_id] = min(
            weighted_points * 0.8,
            reduction_by_finding[task.finding_id] + weighted_points * task.effectiveness / 100,
        )
    reductions = defaultdict(float)
    for finding_id, points in reduction_by_finding.items():
        reductions[findings_by_id[finding_id]["domain"]] += points
    remaining = {}
    for key, item in base["domain_scores"].items():
        if item["score"] is None:
            continue
        reduction = min(item["score"], reductions[key])
        remaining[key] = max(0, item["score"] - reduction)
        item["verified_reduction"] = round(reduction, 1)
        item["residual_score"] = round(remaining[key], 1)
        item["residual_severity"] = severity(remaining[key])
    weights = {key: weight for key, _name, weight in DOMAINS}
    denominator = sum(weights[k] for k in remaining)
    residual = (
        sum(score * weights[key] for key, score in remaining.items()) / denominator
        if denominator
        else None
    )
    base["residual_score"] = round(residual, 1) if residual is not None else None
    base["residual_severity"] = severity(residual) if residual is not None else "Not Assessed"
    base["verified_reduction"] = round(
        (base["inherent_score"] or 0) - (base["residual_score"] or 0), 1
    )
    base["domain_scores"] = {**base["domain_scores"]}
    return base


@app.get("/api/v1/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "demo_mode": settings.demo_mode
        or settings.database_url == "sqlite:///./ai_risk_manager_demo.db",
    }


@app.get("/api/v1/setup/status")
def setup_status(db: DBSession = Depends(get_db)):
    return {"needs_admin": db.query(User).count() == 0}


@app.post("/api/v1/setup/admin")
def setup_admin(payload: dict, request: Request, db: DBSession = Depends(get_db)):
    client_host = request.client.host if request.client else None
    if client_host not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(403, "Initial administrator setup is available only over loopback")
    if db.query(User).count() != 0:
        raise HTTPException(409, "Initial administrator has already been created")
    name, email, password = (
        payload.get("name", "").strip(),
        payload.get("email", "").strip().lower(),
        payload.get("password", ""),
    )
    if len(name) < 1 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(422, "Enter a name and valid email")
    if len(password) < 12:
        raise HTTPException(422, "Use a password with at least 12 characters")
    user = User(name=name[:160], email=email, password_hash=hash_password(password), role="Admin")
    db.add(user)
    db.flush()
    audit(db, user, "admin.initialized", "user", user.id)
    db.commit()
    response = Response(status_code=201)
    start_session(response, user, db)
    db.commit()
    return response


@app.post("/api/v1/auth/login")
def login(payload: LoginIn, request: Request, db: DBSession = Depends(get_db)):
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    attempts = login_attempts[key]
    while attempts and now - attempts[0] > 60:
        attempts.popleft()
    if len(attempts) >= 10:
        raise HTTPException(429, "Too many login attempts; wait one minute")
    attempts.append(now)
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not user.active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect")
    response = Response(status_code=204)
    start_session(response, user, db)
    db.commit()
    return response


@app.post("/api/v1/auth/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    db: DBSession = Depends(get_db),
    user: User = Depends(current_user),
):
    raw = request.cookies.get(COOKIE)
    if raw:
        session = db.query(Session).filter_by(token_hash=token_digest(raw)).first()
        if session:
            db.delete(session)
    audit(db, user, "auth.logout", "user", user.id)
    db.commit()
    response.delete_cookie(COOKIE, path="/")


@app.get("/api/v1/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


@app.get("/api/v1/admin/users")
def list_users(db: DBSession = Depends(get_db), _user: User = Depends(require_admin)):
    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role,
            "active": u.active,
            "created_at": u.created_at.isoformat(),
        }
        for u in db.query(User).order_by(User.created_at).all()
    ]


@app.post("/api/v1/admin/users", status_code=201)
def create_user(
    payload: UserCreate, db: DBSession = Depends(get_db), user: User = Depends(require_admin)
):
    email = payload.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(422, "Enter a valid email")
    if payload.role not in {"Admin", "Analyst"}:
        raise HTTPException(422, "Role must be Admin or Analyst")
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "An account with this email already exists")
    new_user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(new_user)
    db.flush()
    audit(db, user, "user.created", "user", new_user.id)
    db.commit()
    db.refresh(new_user)
    return {
        "id": new_user.id,
        "name": new_user.name,
        "email": new_user.email,
        "role": new_user.role,
        "active": new_user.active,
        "created_at": new_user.created_at.isoformat(),
    }


@app.get("/api/v1/questionnaire")
def questionnaire(_user: User = Depends(current_user)):
    return {
        "domains": [{"id": key, "name": name, "weight": weight} for key, name, weight in DOMAINS],
        "questions": QUESTIONS,
    }


@app.get("/api/v1/frameworks")
def framework_references(_user: User = Depends(current_user)):
    return {
        "references": [
            {
                "name": "NIST AI Risk Management Framework 1.0",
                "version": "1.0",
                "url": "https://www.nist.gov/itl/ai-risk-management-framework",
                "mapping_level": "Function-level reference only",
                "functions": ["Govern", "Map", "Measure", "Manage"],
                "note": "This product does not claim certification or a control-by-control NIST mapping.",
            },
            {
                "name": "OWASP GenAI Security Project Top 10 for LLM Applications",
                "version": "2026",
                "url": "https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/",
                "mapping_level": "Context reference only",
                "note": "Use the source publication to determine applicability; no automated compliance claim is made.",
            },
        ]
    }


@app.get("/api/v1/systems")
def list_systems(
    search: str = "",
    archived: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: DBSession = Depends(get_db),
    _user: User = Depends(current_user),
):
    query = db.query(AISystem).filter(AISystem.archived == archived)
    if search:
        query = query.filter(AISystem.name.ilike(f"%{search[:100]}%"))
    total = query.count()
    rows = (
        query.order_by(AISystem.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [system_json(s) for s in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.post("/api/v1/systems", status_code=201)
def create_system(
    payload: SystemIn, db: DBSession = Depends(get_db), user: User = Depends(current_user)
):
    if payload.criticality not in {"Low", "Medium", "High", "Critical"}:
        raise HTTPException(422, "Invalid criticality")
    s = AISystem(**payload.model_dump())
    db.add(s)
    db.flush()
    audit(db, user, "system.created", "system", s.id)
    db.commit()
    db.refresh(s)
    return system_json(s)


@app.get("/api/v1/systems/{system_id}")
def get_system(
    system_id: int, db: DBSession = Depends(get_db), _user: User = Depends(current_user)
):
    s = db.get(AISystem, system_id)
    if not s:
        raise HTTPException(404, "System not found")
    return system_json(s)


@app.patch("/api/v1/systems/{system_id}")
def update_system(
    system_id: int,
    payload: SystemIn,
    db: DBSession = Depends(get_db),
    user: User = Depends(current_user),
):
    s = db.get(AISystem, system_id)
    if not s:
        raise HTTPException(404, "System not found")
    for k, v in payload.model_dump().items():
        setattr(s, k, v)
    audit(db, user, "system.updated", "system", s.id)
    db.commit()
    db.refresh(s)
    return system_json(s)


@app.post("/api/v1/systems/{system_id}/archive")
def archive_system(
    system_id: int, db: DBSession = Depends(get_db), user: User = Depends(current_user)
):
    s = db.get(AISystem, system_id)
    if not s:
        raise HTTPException(404, "System not found")
    s.archived = True
    audit(db, user, "system.archived", "system", s.id)
    db.commit()
    return {"archived": True}


@app.get("/api/v1/systems/{system_id}/components")
def list_components(
    system_id: int, db: DBSession = Depends(get_db), _user: User = Depends(current_user)
):
    if not db.get(AISystem, system_id):
        raise HTTPException(404, "System not found")
    return [
        component_data(c)
        for c in db.query(SystemComponent)
        .filter_by(system_id=system_id)
        .order_by(SystemComponent.id)
        .all()
    ]


@app.post("/api/v1/systems/{system_id}/components", status_code=201)
def create_component(
    system_id: int,
    payload: SystemComponentIn,
    db: DBSession = Depends(get_db),
    user: User = Depends(current_user),
):
    if not db.get(AISystem, system_id):
        raise HTTPException(404, "System not found")
    if payload.component_type not in {
        "Model",
        "Application",
        "Data",
        "Provider",
        "Tool",
        "Infrastructure",
        "Other",
    }:
        raise HTTPException(422, "Invalid component type")
    data = payload.model_dump()
    reason = data.pop("reason")
    c = SystemComponent(system_id=system_id, **data)
    db.add(c)
    db.flush()
    db.add(
        ComponentEvent(
            component_id=c.id,
            user_id=user.id,
            action="created",
            after_json=component_data(c),
            reason=reason,
        )
    )
    audit(db, user, "component.created", "component", c.id, reason)
    db.commit()
    db.refresh(c)
    return component_data(c)


@app.patch("/api/v1/components/{component_id}")
def update_component(
    component_id: int,
    payload: SystemComponentIn,
    db: DBSession = Depends(get_db),
    user: User = Depends(current_user),
):
    c = db.get(SystemComponent, component_id)
    if not c:
        raise HTTPException(404, "Component not found")
    if payload.component_type not in {
        "Model",
        "Application",
        "Data",
        "Provider",
        "Tool",
        "Infrastructure",
        "Other",
    }:
        raise HTTPException(422, "Invalid component type")
    before = component_data(c)
    data = payload.model_dump()
    reason = data.pop("reason")
    for key, value in data.items():
        setattr(c, key, value)
    c.updated_at = datetime.now(timezone.utc)
    db.add(
        ComponentEvent(
            component_id=c.id,
            user_id=user.id,
            action="updated",
            before_json=before,
            after_json=component_data(c),
            reason=reason,
        )
    )
    audit(db, user, "component.updated", "component", c.id, reason)
    db.commit()
    db.refresh(c)
    return component_data(c)


@app.get("/api/v1/components/{component_id}/history")
def component_history(
    component_id: int, db: DBSession = Depends(get_db), _user: User = Depends(current_user)
):
    if not db.get(SystemComponent, component_id):
        raise HTTPException(404, "Component not found")
    return [
        {
            "id": e.id,
            "action": e.action,
            "before": e.before_json,
            "after": e.after_json,
            "reason": e.reason,
            "created_at": e.created_at.isoformat(),
        }
        for e in db.query(ComponentEvent)
        .filter_by(component_id=component_id)
        .order_by(ComponentEvent.created_at.desc())
        .all()
    ]


@app.get("/api/v1/systems/{system_id}/evidence")
def list_evidence(
    system_id: int, db: DBSession = Depends(get_db), _user: User = Depends(current_user)
):
    if not db.get(AISystem, system_id):
        raise HTTPException(404, "System not found")
    return [
        evidence_state(e)
        for e in db.query(EvidenceRecord)
        .filter_by(system_id=system_id)
        .order_by(EvidenceRecord.created_at.desc())
        .all()
    ]


@app.post("/api/v1/systems/{system_id}/evidence", status_code=201)
def create_evidence(
    system_id: int,
    payload: EvidenceRecordIn,
    db: DBSession = Depends(get_db),
    user: User = Depends(current_user),
):
    if not db.get(AISystem, system_id):
        raise HTTPException(404, "System not found")
    data = payload.model_dump()
    reason = data.pop("reason")
    if data["source_type"] not in {"Document", "URL", "Ticket", "Repository", "Report", "Other"}:
        raise HTTPException(422, "Invalid evidence source type")
    if data["question_id"] and data["question_id"] not in {q["id"] for q in QUESTIONS}:
        raise HTTPException(422, "Unknown question ID")
    component_id = data.get("component_id")
    if (
        component_id
        and not db.query(SystemComponent).filter_by(id=component_id, system_id=system_id).first()
    ):
        raise HTTPException(422, "Component must belong to this system")
    e = EvidenceRecord(system_id=system_id, created_by=user.id, **data)
    db.add(e)
    db.flush()
    audit(db, user, "evidence.created", "evidence", e.id, reason)
    db.commit()
    db.refresh(e)
    return evidence_state(e)


@app.post("/api/v1/evidence/{evidence_id}/review")
def review_evidence(
    evidence_id: int,
    payload: EvidenceReviewIn,
    db: DBSession = Depends(get_db),
    user: User = Depends(require_admin),
):
    e = db.get(EvidenceRecord, evidence_id)
    if not e:
        raise HTTPException(404, "Evidence record not found")
    if payload.status not in {"Reviewed", "Rejected"}:
        raise HTTPException(422, "Review status must be Reviewed or Rejected")
    e.status = payload.status
    e.review_note = payload.review_note.strip()
    e.reviewed_by = user.id
    e.reviewed_at = datetime.now(timezone.utc)
    audit(db, user, "evidence.reviewed", "evidence", e.id, payload.review_note)
    db.commit()
    db.refresh(e)
    return evidence_state(e)


@app.get("/api/v1/systems/{system_id}/assessments")
def system_assessments(
    system_id: int, db: DBSession = Depends(get_db), _user: User = Depends(current_user)
):
    if not db.get(AISystem, system_id):
        raise HTTPException(404, "System not found")
    rows = (
        db.query(Assessment)
        .filter_by(system_id=system_id)
        .order_by(Assessment.version.desc())
        .all()
    )
    return [assessment_json(a) for a in rows]


@app.post("/api/v1/systems/{system_id}/assessments", status_code=201)
def create_assessment(
    system_id: int, db: DBSession = Depends(get_db), user: User = Depends(current_user)
):
    s = db.get(AISystem, system_id)
    if not s or s.archived:
        raise HTTPException(404, "Active system not found")
    version = db.query(Assessment).filter_by(system_id=system_id).count() + 1
    a = Assessment(system_id=system_id, version=version)
    db.add(a)
    db.flush()
    audit(db, user, "assessment.created", "assessment", a.id)
    db.commit()
    db.refresh(a)
    return assessment_json(a)


@app.get("/api/v1/assessments/{assessment_id}")
def get_assessment(
    assessment_id: int, db: DBSession = Depends(get_db), _user: User = Depends(current_user)
):
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    return assessment_json(a)


@app.put("/api/v1/assessments/{assessment_id}/answers")
def save_answers(
    assessment_id: int,
    payload: AnswersIn,
    db: DBSession = Depends(get_db),
    user: User = Depends(current_user),
):
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    if a.status == "Submitted":
        raise HTTPException(409, "Submitted assessment is immutable; create a new version")
    known = {q["id"] for q in QUESTIONS}
    merged = dict(a.answers or {})
    for qid, item in payload.answers.items():
        if qid not in known:
            raise HTTPException(422, f"Unknown question: {qid}")
        answer = item.model_dump()
        evidence_ids = list(dict.fromkeys(answer["evidence_ids"]))
        if evidence_ids:
            records = (
                db.query(EvidenceRecord)
                .filter(
                    EvidenceRecord.id.in_(evidence_ids), EvidenceRecord.system_id == a.system_id
                )
                .all()
            )
            if len(records) != len(evidence_ids):
                raise HTTPException(422, "Every linked evidence record must belong to this system")
            if any(e.question_id not in (None, qid) for e in records):
                raise HTTPException(422, "Evidence record is linked to a different question")
            states = [evidence_state(e) for e in records]
            answer["evidence_status"] = (
                "Reviewed"
                if any(x["freshness"] == "Current" for x in states)
                else "Provided-unverified"
            )
        else:
            answer["evidence_status"] = (
                "Provided-unverified" if answer["evidence_reference"].strip() else "Not provided"
            )
        if answer["answer"] not in (*ANSWERS.keys(), "Not applicable"):
            raise HTTPException(422, "Invalid answer choice")
        if answer["answer"] == "Not applicable" and not answer["na_reason"].strip():
            raise HTTPException(422, "A reason is required for Not applicable")
        if answer["evidence_status"] not in ("Not provided", "Provided-unverified", "Reviewed"):
            raise HTTPException(422, "Invalid evidence status")
        answer["evidence_status"] = answer["evidence_status"]
        merged[qid] = answer
    a.answers = merged
    a.impact = payload.impact
    a.likelihood = payload.likelihood
    a.result = calculate(merged, a.impact, a.likelihood)
    audit(db, user, "assessment.answers_saved", "assessment", a.id)
    db.commit()
    db.refresh(a)
    return assessment_json(a)


@app.post("/api/v1/assessments/{assessment_id}/calculate")
def calculate_assessment(
    assessment_id: int, db: DBSession = Depends(get_db), _user: User = Depends(current_user)
):
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    return recalculate_residual(a, db)


@app.post("/api/v1/assessments/{assessment_id}/submit")
def submit_assessment(
    assessment_id: int, db: DBSession = Depends(get_db), user: User = Depends(current_user)
):
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    if a.status == "Submitted":
        raise HTTPException(409, "Assessment is already submitted")
    result = calculate(a.answers or {}, a.impact, a.likelihood)
    missing = [
        q["id"]
        for q in QUESTIONS
        if q["id"] not in (a.answers or {}) or not (a.answers or {})[q["id"]].get("answer")
    ]
    if missing:
        raise HTTPException(
            422, f"Complete all questionnaire items before submitting ({len(missing)} unanswered)"
        )
    a.result = result
    a.status = "Submitted"
    a.submitted_at = datetime.now(timezone.utc)
    a.components_snapshot = [
        component_data(c)
        for c in db.query(SystemComponent)
        .filter_by(system_id=a.system_id, active=True)
        .order_by(SystemComponent.id)
        .all()
    ]
    a.replay_snapshot = {
        "snapshot_version": 1,
        "assessment_id": a.id,
        "system_id": a.system_id,
        "assessment_version": a.version,
        "submitted_at": a.submitted_at.isoformat(),
        "formula_version": result.get("formula_version", FORMULA_VERSION),
        "answers": a.answers or {},
        "impact": a.impact,
        "likelihood": a.likelihood,
        "result": result,
        "components": a.components_snapshot,
        "evidence": evidence_snapshot(db, a, a.submitted_at),
    }
    a.replay_hash = snapshot_hash(a.replay_snapshot)
    audit(db, user, "assessment.submitted", "assessment", a.id)
    db.commit()
    db.refresh(a)
    return assessment_json(a)


@app.get("/api/v1/assessments/{assessment_id}/results")
def assessment_results(
    assessment_id: int, db: DBSession = Depends(get_db), _user: User = Depends(current_user)
):
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    result = recalculate_residual(a, db)
    linked = {
        eid
        for ans in (a.answers or {}).values()
        if isinstance(ans, dict)
        for eid in ans.get("evidence_ids", [])
    }
    records = db.query(EvidenceRecord).filter(EvidenceRecord.id.in_(linked)).all() if linked else []
    result["evidence_freshness"] = [evidence_state(e) for e in records]
    result["stale_evidence_count"] = sum(
        1 for e in records if evidence_state(e)["freshness"] == "Stale"
    )
    return result


@app.get("/api/v1/systems/{system_id}/replay")
def assessment_replay(
    system_id: int,
    from_assessment_id: int,
    to_assessment_id: int,
    db: DBSession = Depends(get_db),
    _user: User = Depends(current_user),
):
    if from_assessment_id == to_assessment_id:
        raise HTTPException(422, "Choose two different assessments")
    left = db.get(Assessment, from_assessment_id)
    right = db.get(Assessment, to_assessment_id)
    if not left or not right or left.system_id != system_id or right.system_id != system_id:
        raise HTTPException(404, "Both assessments must belong to this system")
    if left.status != "Submitted" or right.status != "Submitted":
        raise HTTPException(409, "Replay requires two submitted assessment versions")
    left_integrity = assessment_replay_integrity(left)
    right_integrity = assessment_replay_integrity(right)
    left_snapshot = left.replay_snapshot if left_integrity == "verified" else None
    right_snapshot = right.replay_snapshot if right_integrity == "verified" else None
    before_answers = (left_snapshot or {}).get("answers", left.answers or {})
    after_answers = (right_snapshot or {}).get("answers", right.answers or {})
    changes = []
    for q in QUESTIONS:
        qid = q["id"]
        before = before_answers.get(qid, {})
        after = after_answers.get(qid, {})
        answer_changed = before.get("answer") != after.get("answer")
        evidence_changed = before.get("evidence_status", "Not provided") != after.get(
            "evidence_status", "Not provided"
        ) or sorted(before.get("evidence_ids", [])) != sorted(after.get("evidence_ids", []))
        reason_changed = before.get("na_reason", "") != after.get("na_reason", "")
        if answer_changed or evidence_changed or reason_changed:
            changes.append(
                {
                    "question_id": qid,
                    "title": q["title"],
                    "domain": q["domain"],
                    "answer": {"before": before.get("answer"), "after": after.get("answer")}
                    if answer_changed
                    else None,
                    "evidence": {
                        "status_before": before.get("evidence_status", "Not provided"),
                        "status_after": after.get("evidence_status", "Not provided"),
                        "ids_before": sorted(before.get("evidence_ids", [])),
                        "ids_after": sorted(after.get("evidence_ids", [])),
                    }
                    if evidence_changed
                    else None,
                    "not_applicable_reason_changed": reason_changed,
                }
            )
    left_score = (
        (left_snapshot or {}).get("result")
        or left.result
        or calculate(before_answers, left.impact, left.likelihood)
    )
    right_score = (
        (right_snapshot or {}).get("result")
        or right.result
        or calculate(after_answers, right.impact, right.likelihood)
    )
    left_formula = left_score.get("formula_version")
    right_formula = right_score.get("formula_version")
    attribution = score_change_attribution(
        before_answers,
        after_answers,
        (left_snapshot or {}).get("impact", left.impact),
        (left_snapshot or {}).get("likelihood", left.likelihood),
        (right_snapshot or {}).get("impact", right.impact),
        (right_snapshot or {}).get("likelihood", right.likelihood),
        left_formula,
        right_formula,
        left_score.get("inherent_score"),
        right_score.get("inherent_score"),
    )
    if left_integrity == "mismatch" or right_integrity == "mismatch":
        attribution = {
            "available": False,
            "reason": "A saved replay snapshot failed its integrity check; score attribution is withheld.",
        }

    left_components = (left_snapshot or {}).get("components", left.components_snapshot)
    right_components = (right_snapshot or {}).get("components", right.components_snapshot)
    components_before = {c["id"]: c for c in (left_components or [])}
    components_after = {c["id"]: c for c in (right_components or [])}
    component_history_available = left_components is not None and right_components is not None
    component_changes = {
        "available": component_history_available,
        "added": [components_after[k] for k in components_after.keys() - components_before.keys()]
        if component_history_available
        else [],
        "removed": [
            components_before[k] for k in components_before.keys() - components_after.keys()
        ]
        if component_history_available
        else [],
        "changed": [
            {"before": components_before[k], "after": components_after[k]}
            for k in components_before.keys() & components_after.keys()
            if components_before[k] != components_after[k]
        ]
        if component_history_available
        else [],
    }
    score_before = left_score.get("inherent_score")
    score_after = right_score.get("inherent_score")
    domain_keys = set(left_score.get("domain_scores", {})) | set(
        right_score.get("domain_scores", {})
    )
    domain_deltas = {}
    for key in sorted(domain_keys):
        before = left_score.get("domain_scores", {}).get(key, {}).get("score")
        after = right_score.get("domain_scores", {}).get(key, {}).get("score")
        domain_deltas[key] = {
            "before": before,
            "after": after,
            "delta": round(after - before, 1) if before is not None and after is not None else None,
        }

    left_evidence = {e["id"]: e for e in (left_snapshot or {}).get("evidence", [])}
    right_evidence = {e["id"]: e for e in (right_snapshot or {}).get("evidence", [])}
    evidence_history_available = left_integrity == "verified" and right_integrity == "verified"
    evidence_changes = (
        [
            {"before": left_evidence.get(eid), "after": right_evidence.get(eid)}
            for eid in sorted(left_evidence.keys() | right_evidence.keys())
            if left_evidence.get(eid) != right_evidence.get(eid)
        ]
        if evidence_history_available
        else []
    )
    linked_ids = {
        evidence_id
        for answer in after_answers.values()
        if isinstance(answer, dict)
        for evidence_id in answer.get("evidence_ids", [])
    }
    current_records = (
        db.query(EvidenceRecord).filter(EvidenceRecord.id.in_(linked_ids)).all()
        if linked_ids
        else []
    )
    current_evidence_states = [evidence_state(e) for e in current_records]
    stale_now = [e for e in current_evidence_states if e["freshness"] == "Stale"]

    current_components = [
        component_data(c)
        for c in db.query(SystemComponent)
        .filter_by(system_id=system_id, active=True)
        .order_by(SystemComponent.id)
        .all()
    ]
    current_component_map = {c["id"]: c for c in current_components}
    component_drift = {
        "available": right_components is not None,
        "added": [
            current_component_map[k] for k in current_component_map.keys() - components_after.keys()
        ]
        if right_components is not None
        else [],
        "removed": [
            components_after[k] for k in components_after.keys() - current_component_map.keys()
        ]
        if right_components is not None
        else [],
        "changed": [
            {"at_assessment": components_after[k], "now": current_component_map[k]}
            for k in components_after.keys() & current_component_map.keys()
            if components_after[k] != current_component_map[k]
        ]
        if right_components is not None
        else [],
    }
    impacted_questions = sorted(
        {
            e["question_id"]
            for e in (right_snapshot or {}).get("evidence", [])
            if e.get("question_id")
            and (
                e.get("freshness") == "Stale"
                or e.get("id") in {current["id"] for current in stale_now}
                or e.get("component_id")
                in {
                    c.get("id")
                    for c in (
                        component_drift["added"]
                        + component_drift["removed"]
                        + [x["now"] for x in component_drift["changed"]]
                    )
                }
            )
        }
    )
    drift_detected = bool(
        stale_now
        or component_drift["added"]
        or component_drift["removed"]
        or component_drift["changed"]
    )
    return {
        "system_id": system_id,
        "from": {
            "id": left.id,
            "version": left.version,
            "formula_version": left_formula,
            "snapshot_integrity": left_integrity,
            "snapshot_hash": left.replay_hash,
        },
        "to": {
            "id": right.id,
            "version": right.version,
            "formula_version": right_formula,
            "snapshot_integrity": right_integrity,
            "snapshot_hash": right.replay_hash,
        },
        "question_changes": changes,
        "evidence_record_changes": evidence_changes,
        "evidence_history_available": evidence_history_available,
        "score_delta": {
            "inherent_before": score_before,
            "inherent_after": score_after,
            "inherent": round(score_after - score_before, 1)
            if score_before is not None and score_after is not None
            else None,
            "domains": domain_deltas,
            "attribution": attribution,
        },
        "component_changes": component_changes,
        "evidence_freshness_now": stale_now,
        "component_drift_since_later_assessment": component_drift,
        "reassessment": {
            "recommended": drift_detected,
            "impacted_question_ids": impacted_questions,
            "reason": "Evidence or component state has changed since the later submitted assessment."
            if drift_detected
            else "No stale linked evidence or component changes were detected.",
        },
        "history_note": "Verified snapshots are hash-checked. Older assessments without a saved replay snapshot are compared from their stored answer and result fields; their evidence-at-submission history cannot be confirmed.",
    }


@app.get("/api/v1/risks")
def risk_register(
    severity_filter: str = "",
    domain: str = "",
    search: str = "",
    db: DBSession = Depends(get_db),
    _user: User = Depends(current_user),
):
    rows = (
        db.query(Assessment)
        .filter_by(status="Submitted")
        .order_by(Assessment.submitted_at.desc())
        .all()
    )
    out = []
    for a in rows:
        result = recalculate_residual(a, db)
        for driver in result["findings"]:
            row = {
                **driver,
                "assessment_id": a.id,
                "system_id": a.system_id,
                "system_name": a.system.name,
                "severity": result["inherent_severity"],
                "score": result["inherent_score"],
                "recommendation": recommendation_for(driver["question_id"]),
            }
            if severity_filter and row["severity"] != severity_filter:
                continue
            if domain and row["domain"] != domain:
                continue
            if search and search.lower() not in (row["title"] + row["system_name"]).lower():
                continue
            out.append(row)
    return out


@app.post("/api/v1/assessments/{assessment_id}/mitigations", status_code=201)
def create_mitigation(
    assessment_id: int,
    payload: MitigationIn,
    db: DBSession = Depends(get_db),
    user: User = Depends(current_user),
):
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    if payload.finding_id not in {q["id"] for q in QUESTIONS}:
        raise HTTPException(422, "Invalid finding ID")
    if payload.status not in {"Planned", "In Progress", "Implemented"}:
        raise HTTPException(422, "Invalid status")
    if payload.status == "Implemented":
        raise HTTPException(422, "Use the verify action after implementation")
    item = Mitigation(assessment_id=assessment_id, **payload.model_dump())
    db.add(item)
    db.flush()
    audit(db, user, "mitigation.created", "mitigation", item.id)
    db.commit()
    db.refresh(item)
    return mitigation_json(item)


def mitigation_json(m):
    return {
        "id": m.id,
        "assessment_id": m.assessment_id,
        "title": m.title,
        "finding_id": m.finding_id,
        "owner": m.owner,
        "due_date": m.due_date,
        "status": m.status,
        "effectiveness": m.effectiveness,
        "justification": m.justification,
        "evidence_reference": m.evidence_reference,
        "verified": bool(m.verified_at),
        "verified_at": m.verified_at.isoformat() if m.verified_at else None,
    }


@app.get("/api/v1/mitigations")
def list_mitigations(db: DBSession = Depends(get_db), _user: User = Depends(current_user)):
    return [mitigation_json(m) for m in db.query(Mitigation).order_by(Mitigation.due_date).all()]


@app.patch("/api/v1/mitigations/{mitigation_id}")
def update_mitigation(
    mitigation_id: int,
    payload: MitigationUpdate,
    db: DBSession = Depends(get_db),
    user: User = Depends(current_user),
):
    m = db.get(Mitigation, mitigation_id)
    if not m:
        raise HTTPException(404, "Mitigation not found")
    data = payload.model_dump(exclude_unset=True)
    if m.verified_at and any(k in data for k in ("status", "effectiveness", "evidence_reference")):
        raise HTTPException(409, "Verified mitigation is immutable")
    if data.get("status") == "Implemented":
        raise HTTPException(422, "Use the verify action after implementation")
    if data.get("status") and data["status"] not in {"Planned", "In Progress"}:
        raise HTTPException(422, "Invalid status")
    for k, v in data.items():
        setattr(m, k, v)
    audit(db, user, "mitigation.updated", "mitigation", m.id)
    db.commit()
    return mitigation_json(m)


@app.post("/api/v1/mitigations/{mitigation_id}/verify")
def verify_mitigation(
    mitigation_id: int,
    payload: dict,
    db: DBSession = Depends(get_db),
    user: User = Depends(require_admin),
):
    m = db.get(Mitigation, mitigation_id)
    if not m:
        raise HTTPException(404, "Mitigation not found")
    evidence = (payload.get("evidence_reference") or "").strip()
    reason = (payload.get("justification") or "").strip()
    if not evidence or not reason or m.status not in {"Planned", "In Progress", "Implemented"}:
        raise HTTPException(422, "Verification requires evidence and justification")
    effectiveness = payload.get("effectiveness", m.effectiveness)
    if not isinstance(effectiveness, int) or not 0 <= effectiveness <= 80:
        raise HTTPException(422, "Effectiveness must be between 0 and 80")
    m.status = "Implemented"
    m.evidence_reference = evidence[:2000]
    m.justification = reason[:2000]
    m.effectiveness = effectiveness
    m.verified_by = user.id
    m.verified_at = datetime.now(timezone.utc)
    audit(db, user, "mitigation.verified", "mitigation", m.id, reason)
    db.commit()
    db.refresh(m)
    return mitigation_json(m)


@app.get("/api/v1/dashboard/summary")
def dashboard(db: DBSession = Depends(get_db), _user: User = Depends(current_user)):
    systems = db.query(AISystem).filter_by(archived=False).all()
    assessments = db.query(Assessment).filter_by(status="Submitted").all()
    tasks = db.query(Mitigation).all()
    latest = {}
    for a in assessments:
        if a.system_id not in latest or a.version > latest[a.system_id].version:
            latest[a.system_id] = a
    by_severity = {
        s: 0 for s in ["Low", "Moderate", "High", "Very High", "Critical", "Not Assessed"]
    }
    high_findings = 0
    for a in latest.values():
        result = recalculate_residual(a, db)
        by_severity[result["inherent_severity"]] = (
            by_severity.get(result["inherent_severity"], 0) + 1
        )
        if result["inherent_severity"] in {"High", "Very High", "Critical"}:
            high_findings += sum(1 for d in result["findings"] if d["adjusted_risk"] >= 0.75)
    today = datetime.now(timezone.utc).date().isoformat()
    open_tasks = [m for m in tasks if m.status != "Implemented"]
    overdue = sum(1 for m in open_tasks if m.due_date and m.due_date < today)
    recent = sorted(assessments, key=lambda x: x.submitted_at or x.created_at, reverse=True)[:6]
    return {
        "systems_total": len(systems),
        "systems_assessed": len(latest),
        "risk_distribution": by_severity,
        "open_high_findings": high_findings,
        "mitigations_open": len(open_tasks),
        "mitigations_overdue": overdue,
        "mitigations_complete": sum(1 for m in tasks if m.verified_at),
        "recent_assessments": [
            {
                "id": a.id,
                "system_id": a.system_id,
                "system_name": a.system.name,
                "version": a.version,
                "score": recalculate_residual(a, db)["inherent_score"],
                "severity": recalculate_residual(a, db)["inherent_severity"],
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            }
            for a in recent
        ],
    }


@app.get("/api/v1/audit-events")
def audit_events(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: DBSession = Depends(get_db),
    _user: User = Depends(require_admin),
):
    rows = (
        db.query(AuditEvent)
        .order_by(AuditEvent.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [
        {
            "id": e.id,
            "user_id": e.user_id,
            "action": e.action,
            "entity_type": e.entity_type,
            "entity_id": e.entity_id,
            "reason": e.reason,
            "created_at": e.created_at.isoformat(),
        }
        for e in rows
    ]


@app.get("/api/v1/reports/risks.csv")
def risks_csv(db: DBSession = Depends(get_db), _user: User = Depends(current_user)):
    rows = risk_register(db=db, _user=_user)
    stream = io.StringIO()
    writer = csv.DictWriter(
        stream,
        fieldnames=[
            "system_name",
            "assessment_id",
            "question_id",
            "domain",
            "title",
            "answer",
            "score",
            "severity",
            "recommendation",
        ],
    )
    writer.writeheader()

    def safe_cell(value):
        value = str(value or "")
        return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value

    for r in rows:
        writer.writerow(
            {
                "system_name": safe_cell(r["system_name"]),
                "assessment_id": r["assessment_id"],
                "question_id": r["question_id"],
                "domain": r["domain"],
                "title": safe_cell(r["title"]),
                "answer": r["answer"],
                "score": r["score"],
                "severity": r["severity"],
                "recommendation": safe_cell(r["recommendation"]),
            }
        )
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ai-risk-register.csv"},
    )


@app.get("/api/v1/reports/assessments/{assessment_id}.pdf")
def report_pdf(
    assessment_id: int, db: DBSession = Depends(get_db), _user: User = Depends(current_user)
):
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise HTTPException(503, "Install backend dependencies to generate PDF reports") from exc
    result = recalculate_residual(a, db)
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=letter)
    _, height = letter
    y = height - 54
    lines = [
        "AI Risk Manager",
        f"Assessment report: {a.system.name}",
        f"Version {a.version} | Status: {a.status}",
        f"Formula version: {result['formula_version']}",
        "Decision support only; not certification or proof of safety.",
        f"Inherent score: {result['inherent_score']} ({result['inherent_severity']})",
        f"Residual score: {result['residual_score']} ({result['residual_severity']})",
        f"Confidence: {result['confidence_label']} ({result['confidence']:.0%})",
        f"Context score (impact x likelihood): {result['context_score']}",
        "",
        "Domain results:",
    ]
    for key, item in result["domain_scores"].items():
        lines.append(
            f"{item['name']}: {item['score'] if item['score'] is not None else 'Not Assessed'} | {item['severity']} | reviewed evidence {item['evidence_reviewed']}/{item['applicable_questions']}"
        )
    lines.extend(
        ["", "Top contributing answers:"]
        + [
            f"{d['question_id']} {d['title']} — {d['answer']}, risk {d['adjusted_risk']:.2f}, evidence {d['evidence_status']}"
            for d in result["drivers"]
        ]
    )
    for line in lines:
        pdf.drawString(48, y, line[:110])
        y -= 17
        if y < 55:
            pdf.showPage()
            y = height - 54
    pdf.save()
    buf.seek(0)
    filename = f"assessment-{assessment_id}-v{a.version}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/", response_class=HTMLResponse)
def root():
    frontend = Path(__file__).resolve().parents[2] / "frontend" / "dist" / "index.html"
    if frontend.exists():
        return frontend.read_text(encoding="utf-8")
    return "<h1>AI Risk Manager API</h1><p>Frontend build has not been created. See README.md.</p><p><a href='/docs'>API documentation</a></p>"


frontend_assets = Path(__file__).resolve().parents[2] / "frontend" / "dist" / "assets"
if frontend_assets.exists():
    app.mount("/assets", StaticFiles(directory=frontend_assets), name="frontend-assets")
