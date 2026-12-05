import getpass
import sys

from app.db import SessionLocal
from app.models import AuditEvent, User
from app.security import hash_password


def create_admin():
    db = SessionLocal()
    try:
        if db.query(User).count():
            print("An administrator already exists.", file=sys.stderr)
            raise SystemExit(1)
        name = input("Administrator name: ").strip()
        email = input("Administrator email: ").strip().lower()
        password = getpass.getpass("Password (minimum 12 characters): ")
        if not name or "@" not in email or len(password) < 12:
            print(
                "Provide a name, valid email, and password of at least 12 characters.",
                file=sys.stderr,
            )
            raise SystemExit(2)
        user = User(
            name=name[:160], email=email, password_hash=hash_password(password), role="Admin"
        )
        db.add(user)
        db.flush()
        db.add(
            AuditEvent(
                user_id=user.id,
                action="admin.initialized",
                entity_type="user",
                entity_id=str(user.id),
                reason="",
            )
        )
        db.commit()
        print(f"Administrator created: {email}")
    finally:
        db.close()


def create_user(role):
    if role not in {"Admin", "Analyst"}:
        print("Role must be Admin or Analyst.", file=sys.stderr)
        raise SystemExit(2)
    db = SessionLocal()
    try:
        name = input("User name: ").strip()
        email = input("User email: ").strip().lower()
        password = getpass.getpass("Password (minimum 12 characters): ")
        if not name or "@" not in email or len(password) < 12:
            print(
                "Provide a name, valid email, and password of at least 12 characters.",
                file=sys.stderr,
            )
            raise SystemExit(2)
        user = User(name=name[:160], email=email, password_hash=hash_password(password), role=role)
        db.add(user)
        db.flush()
        db.add(
            AuditEvent(
                user_id=user.id,
                action="user.created",
                entity_type="user",
                entity_id=str(user.id),
                reason="Created from local administrator CLI",
            )
        )
        db.commit()
        print(f"{role} account created: {email}")
    finally:
        db.close()


def seed_demo():
    import secrets
    from datetime import datetime, timedelta, timezone

    from app.config import settings
    from app.models import AISystem, Assessment, EvidenceRecord, SystemComponent
    from app.questionnaire import QUESTIONS
    from app.scoring import calculate

    expected = "sqlite:///./ai_risk_manager_demo.db"
    from sqlalchemy.engine import make_url

    parsed_url = make_url(settings.database_url)
    postgres_demo = (
        settings.demo_mode
        and parsed_url.get_backend_name() == "postgresql"
        and parsed_url.database == "ai_risk_manager_demo"
    )
    if settings.database_url != expected and not postgres_demo:
        print(
            "Refusing to seed: use the dedicated SQLite demo database or explicitly enable "
            "DEMO_MODE for a PostgreSQL database named ai_risk_manager_demo. "
            "The demo seed must never target the organization database.",
            file=sys.stderr,
        )
        raise SystemExit(3)

    db = SessionLocal()
    try:
        if db.query(User).count() or db.query(AISystem).count():
            print(
                "Demo database already contains records; refusing to add duplicates.",
                file=sys.stderr,
            )
            raise SystemExit(1)

        password = secrets.token_urlsafe(24)
        admin = User(
            name="Synthetic Demo Administrator",
            email="demo-admin@example.invalid",
            password_hash=hash_password(password),
            role="Admin",
        )
        db.add(admin)
        db.flush()

        systems = [
            AISystem(
                name="DEMO ONLY — Synthetic Customer Support Assistant",
                purpose="Synthetic example used only to demonstrate evidence lineage and version replay.",
                owner="DEMO ONLY — Synthetic Operations Team",
                business_unit="Synthetic demo data",
                model_provider="DEMO ONLY — fictional provider",
                data_categories="Synthetic example data only",
                deployment_type="Synthetic demonstration",
                user_population="Synthetic demonstration users",
                criticality="Medium",
            ),
            AISystem(
                name="DEMO ONLY — Synthetic Document Classifier",
                purpose="Synthetic example used only to demonstrate multiple system inventory records.",
                owner="DEMO ONLY — Synthetic Governance Team",
                business_unit="Synthetic demo data",
                model_provider="DEMO ONLY — fictional provider",
                data_categories="Synthetic example data only",
                deployment_type="Synthetic demonstration",
                user_population="Synthetic demonstration users",
                criticality="Low",
            ),
        ]
        db.add_all(systems)
        db.flush()

        component_sets = []
        evidence_sets = []
        for system, stem in zip(systems, ("Support", "Classifier"), strict=True):
            components = [
                SystemComponent(
                    system_id=system.id,
                    name=f"DEMO ONLY — Synthetic {stem} model",
                    component_type="Model",
                    description="Synthetic demonstration component; not a real deployed system.",
                    version_label="DEMO-v1",
                    provider="DEMO ONLY — fictional provider",
                    active=True,
                ),
                SystemComponent(
                    system_id=system.id,
                    name=f"DEMO ONLY — Synthetic {stem} retrieval store",
                    component_type="Data",
                    description="Synthetic demonstration component with no real data source.",
                    version_label="DEMO-v1",
                    provider="DEMO ONLY — fictional provider",
                    active=True,
                ),
            ]
            db.add_all(components)
            db.flush()
            component_sets.append(components)
            records = []
            for index, q in enumerate(QUESTIONS[:2]):
                records.append(
                    EvidenceRecord(
                        system_id=system.id,
                        component_id=components[index].id,
                        question_id=q["id"],
                        title=f"[SYNTHETIC DEMO] Example source for {q['id']}",
                        source_type="Other",
                        source_reference="SYNTHETIC DEMO ONLY — no real evidence source exists",
                        valid_until=(
                            datetime.now(timezone.utc).date() + timedelta(days=180)
                        ).isoformat(),
                        status="Reviewed",
                        review_note="SYNTHETIC DEMO ONLY — illustrative review note; not an actual review.",
                        created_by=admin.id,
                        reviewed_by=admin.id,
                        reviewed_at=datetime.now(timezone.utc),
                    )
                )
            db.add_all(records)
            db.flush()
            evidence_sets.append(records)

        choices = ["Yes", "Partial", "No", "Unknown"]

        def make_assessment(system, version, offset, components, evidence):
            answers = {}
            for index, q in enumerate(QUESTIONS):
                choice = choices[(index + offset) % len(choices)]
                linked = [evidence[index].id] if index < len(evidence) else []
                answers[q["id"]] = {
                    "answer": choice,
                    "notes": "SYNTHETIC DEMO ONLY — illustrative answer; not an organizational assessment.",
                    "evidence_reference": "",
                    "evidence_status": "Reviewed" if linked else "Not provided",
                    "na_reason": "",
                    "evidence_ids": linked,
                }
            result = calculate(answers, impact=3, likelihood=2)
            snapshot = [
                {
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
                for c in components
            ]
            item = Assessment(
                system_id=system.id,
                version=version,
                status="Submitted",
                answers=answers,
                impact=3,
                likelihood=2,
                result=result,
                components_snapshot=snapshot,
                submitted_at=datetime.now(timezone.utc),
            )
            db.add(item)

        make_assessment(systems[0], 1, 0, component_sets[0], evidence_sets[0])
        make_assessment(systems[0], 2, 1, component_sets[0], evidence_sets[0])
        make_assessment(systems[1], 1, 2, component_sets[1], evidence_sets[1])
        db.add(
            AuditEvent(
                user_id=admin.id,
                action="demo.synthetic_data_seeded",
                entity_type="workspace",
                entity_id="demo",
                reason="Synthetic demonstration records created in isolated demo database.",
            )
        )
        db.commit()
        print("Synthetic demo data created in ai_risk_manager_demo.db only.")
        print("Login email: demo-admin@example.invalid")
        print(f"One-time demo password: {password}")
        print("Do not use these records or credentials as real organizational evidence.")
    finally:
        db.close()


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "create-admin":
    create_admin()
elif __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "create-user":
    create_user(sys.argv[2])
elif __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "seed-demo":
    seed_demo()
elif __name__ == "__main__":
    print("Usage: python -m app.cli create-admin | create-user Admin|Analyst | seed-demo")
