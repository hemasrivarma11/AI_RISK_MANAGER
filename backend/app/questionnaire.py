"""Versioned, static questionnaire metadata. Contains no assessment answers or demo records."""

DOMAINS = [
    ("security", "Security", 20),
    ("privacy", "Privacy & Data Protection", 18),
    ("reliability", "Reliability & Robustness", 16),
    ("safety", "Safety & Human Oversight", 16),
    ("fairness", "Fairness & Bias", 12),
    ("governance", "Governance & Compliance", 10),
    ("transparency", "Transparency & Explainability", 8),
]

_TOPICS = {
    "security": [
        "Endpoint access is protected by authentication and authorization",
        "Prompt injection and untrusted input are addressed",
        "Model and data supply-chain provenance is reviewed",
        "Secrets are protected from prompts, logs and outputs",
        "Permissions follow least privilege",
        "Security events are monitored and escalated",
    ],
    "privacy": [
        "Sensitive data use has a documented review and lawful basis",
        "Data collection is limited to the stated purpose",
        "Retention and deletion rules are documented and enforced",
        "Prompts and outputs are protected from unauthorized disclosure",
        "Training and evaluation data provenance is recorded",
        "Access to personal data is restricted and reviewed",
    ],
    "reliability": [
        "Performance is evaluated on representative inputs",
        "Out-of-distribution and failure behavior is assessed",
        "Errors and unsupported outputs have safe handling",
        "Robustness to adversarial inputs is evaluated",
        "Production behavior and drift are monitored",
        "Fallback and recovery behavior is documented",
    ],
    "safety": [
        "Potential harm scenarios and severity are documented",
        "Human review is applied to consequential decisions",
        "Users can appeal or request human reconsideration",
        "Incidents have a defined escalation path",
        "Safe failure and rollback procedures are available",
        "Operators have authority and training to intervene",
    ],
    "fairness": [
        "Evaluation data represents relevant population groups",
        "Subgroup performance is measured and reviewed",
        "Potential disparate impact is assessed",
        "Accessibility needs are included in evaluation",
        "System limitations and affected groups are documented",
        "A process exists to challenge unfair outcomes",
    ],
    "governance": [
        "A named accountable owner is assigned",
        "Intended use and prohibited use boundaries are documented",
        "Third-party and vendor risks are reviewed",
        "Applicable internal policies are mapped",
        "Material model or data changes trigger reassessment",
        "Audit records and approvals are retained",
    ],
    "transparency": [
        "People are told when they interact with AI where appropriate",
        "Model, data and use-case documentation is maintained",
        "Outputs can be traced to relevant inputs or sources",
        "Explanations fit the decision and user context",
        "Known limitations are communicated to users",
        "Generated content is distinguishable where needed",
    ],
}

QUESTIONS = []
for domain_key, domain_name, _weight in DOMAINS:
    prefix = {
        "security": "SEC",
        "privacy": "PRI",
        "reliability": "REL",
        "safety": "SAF",
        "fairness": "FAI",
        "governance": "GOV",
        "transparency": "TRA",
    }[domain_key]
    for index, title in enumerate(_TOPICS[domain_key], 1):
        QUESTIONS.append(
            {
                "id": f"{prefix}-{index:03d}",
                "domain": domain_key,
                "domain_name": domain_name,
                "title": title,
                "help_text": "Record the current control state and provide a sanitized evidence reference.",
                "weight": 5 if index in (1, 2) else 3,
                "risk_factor": f"{prefix}_{index:03d}",
                "evidence_required": True,
            }
        )

DOMAIN_WEIGHTS = {key: weight for key, _name, weight in DOMAINS}
ANSWERS = {"Yes": 0.0, "Partial": 0.5, "Unknown": 0.75, "No": 1.0}

MITIGATION_GUIDANCE = {
    "security": [
        "Restrict endpoint access by role, rotate credentials, and retain a sanitized access review.",
        "Test prompt and retrieval input boundaries with authorized security reviewers; document findings.",
        "Inventory model artifacts and dependencies, record provenance, and define a patch review cadence.",
    ],
    "privacy": [
        "Document the data purpose and review basis with the privacy owner before processing sensitive data.",
        "Remove fields that are not needed for the use case and record retention and deletion rules.",
        "Limit prompt and output access, redact sensitive values, and review logging and retention settings.",
    ],
    "reliability": [
        "Evaluate the system with representative inputs and retain the approved evaluation summary.",
        "Define fallback and error handling for unsupported, malformed, and out-of-scope inputs.",
        "Set operational monitoring and drift review thresholds appropriate to the use case.",
    ],
    "safety": [
        "Document foreseeable harm scenarios and require review proportional to potential impact.",
        "Define human review, override, and appeal steps for decisions with material consequences.",
        "Practice incident escalation and rollback with accountable operators and record outcomes.",
    ],
    "fairness": [
        "Check evaluation data coverage for affected groups and document known gaps.",
        "Compare performance across relevant groups using an approved evaluation method.",
        "Provide an accessible way to challenge outcomes and route concerns to a responsible reviewer.",
    ],
    "governance": [
        "Assign a named owner and document who can approve changes and accept residual risk.",
        "Record intended-use boundaries and communicate prohibited use to operators.",
        "Maintain review records and trigger reassessment after material system changes.",
    ],
    "transparency": [
        "Tell affected users when AI contributes to an interaction or decision where appropriate.",
        "Maintain model, data, and use-case documentation with dated ownership.",
        "Explain known limits and provide a way for users to request clarification or human review.",
    ],
}


def recommendation_for(question_id: str) -> str:
    question = next((item for item in QUESTIONS if item["id"] == question_id), None)
    if not question:
        return "Review the control with the system owner and document a proportionate mitigation."
    options = MITIGATION_GUIDANCE[question["domain"]]
    index = int(question_id[-1]) - 1
    return options[index % len(options)]
