# Architecture

## Runtime

- `backend/app/main.py` exposes the authenticated FastAPI JSON API and PDF/CSV exports.
- `backend/app/models.py` defines the SQLAlchemy records for users, systems, assessment versions, mitigation tasks, sessions, and audit events.
- `backend/app/questionnaire.py` stores versioned static question and recommendation metadata. It contains no organization or assessment records.
- `backend/app/scoring.py` contains the deterministic scoring function and severity mapping.
- `backend/alembic/` holds schema migrations. Apply them from `backend` with `python -m app.migrate upgrade head`.
- `frontend/src/App.tsx` handles navigation and authentication state. Individual pages and shared UI are split under `frontend/src/components/`; API access and shared types live under `frontend/src/lib/` and `frontend/src/types.ts`.
- SQLite is the default store. Set `DATABASE_URL` to a supported SQLAlchemy PostgreSQL URL after installing its driver to use PostgreSQL.

## Trust boundaries

The browser sends assessor-entered information to the API. The backend validates answers and recalculates every score. Passwords are hashed with scrypt from Python's standard library; session token digests are stored, and the raw token is held in an HttpOnly, SameSite=Lax cookie. Admin checks for evidence review, account administration, audit access, and mitigation verification run on the backend.

Evidence references and assessor notes are user-entered claims. A reference is not evidence that a control passed. Only an Admin reviewer can mark an item Reviewed or verify an Implemented mitigation, and a reference plus justification are required for mitigation verification.

The app has no network AI integration, endpoint scanner, external telemetry, seed data, or background job. Portfolio values are queried from the local database. An empty database produces empty dashboard states.
