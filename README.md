# AI Risk Manager

A local web application for recording AI systems, assessing risks, tracking evidence, comparing assessment versions, and managing mitigations. It is decision support only. It does not certify compliance or prove a system is safe.

When an assessment is submitted, the app now saves the answers, score, formula version, component list, and linked evidence review state as a JSON snapshot with a SHA-256 checksum. Replay checks that checksum and compares saved versions. It attributes the inherent-score difference between answer changes and evidence-status changes using a two-factor Shapley calculation (the average of both change orders). This is a mathematical explanation of the app's scoring formula, not proof that those changes caused real-world harm.
* LIVE DEMO-https://airiskmanager18.vercel.app/
* DEMO LOGIN DETAILS: email:demo11@gmail.com, password:demodemo1118
## Project scope and resume wording

This is a portfolio prototype for AI risk governance workflows. Its scoring is deterministic and rule-based; it does not call a large language model, certify compliance, or independently establish that a system is safe or harmful. The demo database contains synthetic records and is labeled in the interface. Use real organizational information only in a separately configured database, with authorization from the data owner.

Accurate resume bullets:

- Built a full-stack AI risk management prototype with a FastAPI/SQLAlchemy backend and a React/TypeScript interface for AI system inventories, evidence reviews, assessment history, risk tracking, and mitigation workflows.
- Implemented versioned assessment replay using SHA-256 snapshot checks and two-factor Shapley attribution to explain score differences between answer and evidence-status changes.
- Added role-based workflows, an audit trail, and automated backend checks; documented local Windows setup and explicitly labeled synthetic demo data and human-review requirements.

These describe implemented software behavior. They should not be presented as validated real-world risk prediction, regulatory certification, or proof of impact.

## Reviewer walkthrough

1. Follow **Windows: install the project once**.
2. On a fresh clone, follow **Run the already-seeded demo** to start an existing local demo database. If you do not have one yet, follow its **new empty demo database** commands once to migrate and seed it; the seed command prints a local demo password. The database and password are intentionally not committed.
3. In the app, open **Assessment replay**, choose two submitted versions for the same AI system, and select **Compare**. A newly submitted assessment includes a snapshot; older records can be marked as missing a snapshot.
4. Check the snapshot status, score changes, answer/evidence contribution explanation, and any current evidence or component drift. All example values remain synthetic.
5. Run the commands under **Useful commands** to check the backend and build the frontend.

## Current limitations

- This prototype is intended for local demonstration and review. Production deployment needs a security and operational review, managed database/backups, deployment configuration, and organization-specific access controls.
- A SHA-256 checksum detects accidental or unauthorized snapshot changes when the stored snapshot and digest are compared. It is not a digital signature or protection against an attacker who can alter both database fields.
- Score explanations describe how this application's formula changes under saved inputs. They do not establish causal effects in the real world.
- Evidence references and review states are recorded by the app; reviewers must inspect source material and decide whether evidence is valid and mitigations are adequate.
- The included synthetic demo records are for demonstrating the interface only and must not be represented as measured organizational results.

## Project scope and resume wording

This is a portfolio prototype for AI risk governance workflows. Its scoring is deterministic and rule-based; it does not call a large language model, certify compliance, or independently establish that a system is safe or harmful. The demo database contains synthetic records and is labeled in the interface. Use real organizational information only in a separately configured database, with authorization from the data owner.

Accurate resume bullets:

- Built a full-stack AI risk management prototype with a FastAPI/SQLAlchemy backend and a React/TypeScript interface for AI system inventories, evidence reviews, assessment history, risk tracking, and mitigation workflows.
- Implemented versioned assessment replay using SHA-256 snapshot checks and two-factor Shapley attribution to explain score differences between answer and evidence-status changes.
- Added role-based workflows, an audit trail, and automated backend checks; documented local Windows setup and explicitly labeled synthetic demo data and human-review requirements.

These describe implemented software behavior. They should not be presented as validated real-world risk prediction, regulatory certification, or proof of impact.

## Reviewer walkthrough

1. Follow **Windows: install the project once**.
2. Start the seeded demo using **Run the already-seeded demo**. The demo password is generated locally when seeding a new demo database; do not commit passwords or database files.
3. In the app, open **Assessment replay**, choose two submitted versions for the same AI system, and select **Compare**. A newly submitted assessment includes a snapshot; older records can be marked as missing a snapshot.
4. Check the snapshot status, score changes, answer/evidence contribution explanation, and any current evidence or component drift. All example values remain synthetic.
5. Run the commands under **Useful commands** to check the backend and build the frontend.

## Current limitations

- This prototype is intended for local demonstration and review. Production deployment needs a security and operational review, managed database/backups, deployment configuration, and organization-specific access controls.
- A SHA-256 checksum detects snapshot changes when the stored snapshot and digest are compared. It is not a digital signature or protection against an attacker who can alter both database fields.
- Score explanations describe how this application's formula changes under saved inputs. They do not establish causal effects in the real world.
- Evidence references and review states are recorded by the app; reviewers must inspect source material and decide whether evidence is valid and mitigations are adequate.
- The included synthetic demo records are for demonstrating the interface only and must not be represented as measured organizational results.

## Deploy to Vercel (demo deployment)

The repository includes a Vercel FastAPI entry point and builds the React frontend into the same app. Vercel Functions do not provide a persistent writable project filesystem, so do not use SQLite for a hosted deployment. Use PostgreSQL for the hosted database. The following setup uses a dedicated database called `ai_risk_manager_demo` so the synthetic seed command cannot target a general organization database.

1. In Vercel, import this GitHub repository as a project with the repository root as the project root. The build command and Python function files are configured in `vercel.json`.
2. In the Vercel Marketplace, provision a Neon PostgreSQL database on a plan you choose and connect it to the project. Review the provider's current pricing before provisioning.
3. In Neon, create a dedicated database named `ai_risk_manager_demo`, then copy its PostgreSQL connection string. Keep the connection string private.
4. From a local PowerShell window in the project, activate the virtual environment, install the updated backend dependencies, then migrate and seed only the dedicated demo database:

   ```powershell
   Set-Location "C:\path\to\AI_RISK_MANAGER\backend"
   ..\.venv\Scripts\python.exe -m pip install -e ".[dev]"
   $env:DATABASE_URL = "<private connection string for ai_risk_manager_demo>"
   $env:DEMO_MODE = "true"
   ..\.venv\Scripts\python.exe -m app.migrate upgrade head
   ..\.venv\Scripts\python.exe -m app.cli seed-demo
   ```

   Save the one-time demo password locally. The seed command checks both `DEMO_MODE=true` and the database name before it will seed PostgreSQL.
5. In Vercel Project Settings → Environment Variables, set `DATABASE_URL` to that same private connection string, `DEMO_MODE` to `true`, `APP_ENV` to `production`, and `COOKIE_SECURE` to `true`. Apply them to Production and Preview only if you intend to expose the synthetic demo in both.
6. Redeploy from `main`. Open the deployment URL, confirm the **SYNTHETIC DEMO DATA** banner, sign in with the local demo credentials, and verify `/api/v1/health` reports `demo_mode: true`.

Do not paste the database URL or demo password into GitHub, chat, screenshots, or the repository. For an organization deployment, use a separate PostgreSQL database, leave `DEMO_MODE=false`, and initialize a real administrator account instead of seeding demo records. This prototype still requires a security review before handling real organizational information.

## Technology stack

- **Python 3.11+ and FastAPI** run the backend API.
- **SQLAlchemy** reads and writes records. **Alembic** applies database schema changes.
- **SQLite** is the default local database. The demo has its own separate SQLite file.
- **React, TypeScript, and Vite** make and serve the website during development.
- **HTTP JSON requests** connect the website to the backend. Login uses a secure session cookie.
- Risk scores are calculated by the app's versioned, deterministic Python formula. No external AI model is called to produce scores.

## The two databases

- Regular organization database: `backend/ai_risk_manager.db`. A fresh one has no business records. Enter your organization's real information here.
- Demo database: `backend/ai_risk_manager_demo.db`. It contains clearly labeled synthetic example records to demonstrate the screens. Do not use its results as real assessments.

The API chooses its database when it starts. If you switch databases, stop the API with **Ctrl+C**, set `DATABASE_URL` in that same PowerShell window, and start the API again.

## Windows: install the project once

Open PowerShell and run:

```powershell
Set-Location "C:\path\to\AI_RISK_MANAGER" # Replace with the folder where you cloned this repository.
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Set-Location "C:\path\to\AI_RISK_MANAGER\frontend"
npm install
```

These install commands are usually needed only once. If the virtual environment or `node_modules` folder already exists, you can skip the corresponding creation/install command.

## Run the regular app with your own data

You need two PowerShell windows. The commands below use `C:\path\to\AI_RISK_MANAGER` as a placeholder. Replace it with the folder where you cloned this repository.

### Window 1: database and API

```powershell
Set-Location "C:\path\to\AI_RISK_MANAGER\backend"
$env:DATABASE_URL = "sqlite:///./ai_risk_manager.db"
..\.venv\Scripts\python.exe -m app.migrate upgrade head
```

Create an administrator only if you have not already created one in this database:

```powershell
..\.venv\Scripts\python.exe -m app.cli create-admin
```

Now start the API in this same window and leave it running:

```powershell
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Window 2: website

```powershell
Set-Location "C:\path\to\AI_RISK_MANAGER\frontend"
npm run dev
```

Open <http://127.0.0.1:5173> and sign in with the administrator account for the regular database. Leave both windows open while using the app. Press **Ctrl+C** in each to stop the API and website.

## Run the already-seeded demo

The demo has already been created in `backend/ai_risk_manager_demo.db`. **Do not run `seed-demo` again**; the command correctly refuses to add duplicate records.

### Window 1: demo API

Stop any API already using port 8000 first: find its PowerShell window and press **Ctrl+C**. Then open or reuse a PowerShell window and run these commands together in the same window:

```powershell
Set-Location "C:\path\to\AI_RISK_MANAGER\backend"
$env:DATABASE_URL = "sqlite:///./ai_risk_manager_demo.db"
..\.venv\Scripts\python.exe -c "from app.config import settings; print(settings.database_url)"
```

Confirm the printed value is `sqlite:///./ai_risk_manager_demo.db`, then start the API in that same window:

```powershell
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Window 2: website

```powershell
Set-Location "C:\path\to\AI_RISK_MANAGER\frontend"
npm run dev
```

Open <http://127.0.0.1:5173>. You should see a **SYNTHETIC DEMO DATA** warning. Demo login:

- Email: `demo-admin@example.invalid`
- Password: the one-time password printed in the Codex chat when the demo was created.

If you create a new, empty demo database on another machine, migrate it and seed it **once** from `backend`:

```powershell
$env:DATABASE_URL = "sqlite:///./ai_risk_manager_demo.db"
..\.venv\Scripts\python.exe -m app.migrate upgrade head
..\.venv\Scripts\python.exe -m app.cli seed-demo
```

Save the one-time password printed by `seed-demo`. The command refuses to run against the regular database and refuses to seed a non-empty demo database.

## What the screens do

- **Dashboard:** totals and summaries from the selected database, plus recent submitted assessments and mitigation progress.
- **AI systems:** add, edit, archive, and view systems; start assessments; open assessment history.
- **Evidence:** record a reference to a real source, link it to a control or component, and see whether it is reviewed or stale. Admins can review or reject evidence. The app stores references and notes, not uploaded documents.
- **Components:** record the real parts of a system, such as its model, application, data source, provider, or tool. Revisions require a reason and appear in component history.
- **Assessment replay:** compare two submitted versions of the same system. It shows answer and evidence changes, the formula version and snapshot integrity, score differences by domain, and a two-factor explanation of how answer changes and evidence-status changes contributed. It also flags linked evidence that is stale now and components changed since the later submission. Old assessments without snapshots are clearly marked as incomplete history.
- **Risk register:** filter assessment findings and export them to CSV.
- **Mitigations:** track actions and owners. Only an Admin-verified implemented mitigation affects the residual score.
- **Audit trail (Admin):** review recorded actions and their reasons.
- **Settings (Admin):** see accounts and create Analyst or Admin accounts.

## Useful commands

Run from the project root unless the command first changes directory:

```powershell
# Apply database changes to the database selected by DATABASE_URL (run from backend)
Set-Location backend
..\.venv\Scripts\python.exe -m app.migrate upgrade head

# Create another account (run from backend; selects the current DATABASE_URL)
..\.venv\Scripts\python.exe -m app.cli create-user Analyst

# Run backend checks (from the project root)
Set-Location ..
..\.venv\Scripts\python.exe -m pytest backend\tests -q
..\.venv\Scripts\python.exe -m ruff check backend

# Build the frontend for deployment
Set-Location frontend
npm run build
```

API documentation: <http://127.0.0.1:8000/docs>. Health endpoint: <http://127.0.0.1:8000/api/v1/health>.

## Windows Application Control blocks SQLAlchemy's compiled extension

If Python reports `DLL load failed ... sqlalchemy ... _util_cy`, reinstall SQLAlchemy from its source distribution without its optional compiled Cython extensions. Run this only if you see that DLL error; it may need internet access to download the source package.

```powershell
Set-Location "C:\path\to\AI_RISK_MANAGER\backend"
$env:DISABLE_SQLALCHEMY_CEXT = "1"
..\.venv\Scripts\python.exe -m pip install --force-reinstall --no-deps --no-binary=SQLAlchemy "SQLAlchemy==2.1.9"
Remove-Item Env:DISABLE_SQLALCHEMY_CEXT
..\.venv\Scripts\python.exe -c "import sqlalchemy; print(sqlalchemy.__version__)"
```

Then restart the API. The source installation uses SQLAlchemy's Python implementations instead of loading the blocked optional extension.

## macOS and Linux quick start

From the project root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e './backend[dev]'
cp .env.example .env
cd backend
export DATABASE_URL='sqlite:///./ai_risk_manager.db'
../.venv/bin/python -m app.migrate upgrade head
../.venv/bin/python -m app.cli create-admin
../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
cd 'AI RISK MANAGER/frontend'
npm install
npm run dev
```

Open <http://127.0.0.1:5173>.

## Data and human review

- Use real organization data only in the regular database. The optional demo is synthetic and labeled.
- Evidence means a source reference your organization can inspect; no evidence is generated or uploaded by this application.
- A qualified human must review evidence, validate mitigations, interpret findings, and accept risk.
- Historical submitted scores are not silently rewritten when evidence later expires or components change. Create a new assessment version to score current information.
- Avoid putting secrets, passwords, personal records, or unredacted proprietary material in notes.
