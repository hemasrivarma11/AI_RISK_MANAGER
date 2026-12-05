# API reference

The running API publishes its OpenAPI schema and interactive request viewer at `/docs`. All application endpoints use the `/api/v1` prefix. Authentication uses the HttpOnly session cookie returned at login; the browser client sends it automatically.

The root API routes include health and first-administrator setup. Authenticated routes cover the current user, questionnaire, system inventory, assessments and immutable submitted versions, risk register, mitigation tasks, dashboard summary, audit events, and PDF/CSV exports.

Use the interactive OpenAPI page against a local installation to inspect exact schemas and responses. Do not copy fictional records into the live database. The app starts with no users, systems, answers, evidence, or assessments; the first administrator must be created locally before authenticated operations are available.
