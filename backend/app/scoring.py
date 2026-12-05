from app.questionnaire import ANSWERS, DOMAIN_WEIGHTS, DOMAINS, QUESTIONS

FORMULA_VERSION = "1.0"
EVIDENCE_FACTORS = {"Reviewed": 1.0, "Provided-unverified": 1.1, "Not provided": 1.2}


def severity(score: float) -> str:
    if score < 20:
        return "Low"
    if score < 40:
        return "Moderate"
    if score < 60:
        return "High"
    if score < 80:
        return "Very High"
    return "Critical"


def calculate(answers: dict, impact: int | None = None, likelihood: int | None = None) -> dict:
    domain_scores = {}
    domain_detail = {}
    drivers = []
    applicable_total = answered_total = reviewed_total = 0
    for key, name, _weight in DOMAINS:
        entries = []
        for q in (question for question in QUESTIONS if question["domain"] == key):
            answer = answers.get(q["id"], {})
            value = answer.get("answer") if isinstance(answer, dict) else None
            if value == "Not applicable":
                continue
            applicable_total += 1
            if value in ANSWERS:
                answered_total += 1
                evidence = answer.get("evidence_status", "Not provided")
                factor = EVIDENCE_FACTORS.get(evidence, 1.2)
                adjusted = min(1.0, ANSWERS[value] * factor)
                entries.append((q["weight"], adjusted, q, value, evidence))
                if evidence == "Reviewed":
                    reviewed_total += 1
                if adjusted > 0:
                    drivers.append(
                        {
                            "question_id": q["id"],
                            "domain": key,
                            "title": q["title"],
                            "answer": value,
                            "adjusted_risk": round(adjusted, 4),
                            "evidence_status": evidence,
                        }
                    )
        if entries:
            score = 100 * sum(w * val for w, val, *_ in entries) / sum(w for w, *_ in entries)
            domain_scores[key] = score
            domain_detail[key] = {
                "name": name,
                "score": round(score, 1),
                "severity": severity(score),
                "weight": DOMAIN_WEIGHTS[key],
                "applicable_questions": len(entries),
                "evidence_reviewed": sum(e == "Reviewed" for *_, e in entries),
            }
        else:
            domain_detail[key] = {
                "name": name,
                "score": None,
                "severity": "Not Assessed",
                "weight": DOMAIN_WEIGHTS[key],
                "applicable_questions": 0,
                "evidence_reviewed": 0,
            }
    denominator = sum(DOMAIN_WEIGHTS[k] for k in domain_scores)
    inherent = (
        sum(score * DOMAIN_WEIGHTS[key] for key, score in domain_scores.items()) / denominator
        if denominator
        else None
    )
    completion = answered_total / applicable_total if applicable_total else 0
    coverage = reviewed_total / answered_total if answered_total else 0
    confidence = 0.6 * completion + 0.4 * coverage
    context = impact * likelihood if impact is not None and likelihood is not None else None
    drivers.sort(key=lambda item: item["adjusted_risk"], reverse=True)
    return {
        "formula_version": FORMULA_VERSION,
        "domain_scores": domain_detail,
        "inherent_score": round(inherent, 1) if inherent is not None else None,
        "inherent_severity": severity(inherent) if inherent is not None else "Not Assessed",
        "residual_score": round(inherent, 1) if inherent is not None else None,
        "residual_severity": severity(inherent) if inherent is not None else "Not Assessed",
        "verified_reduction": 0.0,
        "impact": impact,
        "likelihood": likelihood,
        "context_score": context,
        "completion": round(completion, 4),
        "evidence_coverage": round(coverage, 4),
        "confidence": round(confidence, 4),
        "confidence_label": "High"
        if confidence >= 0.8
        else "Medium"
        if confidence >= 0.5
        else "Low",
        "answered_questions": answered_total,
        "applicable_questions": applicable_total,
        "drivers": drivers[:5],
        "findings": drivers,
        "unanswered_questions": [
            q["id"]
            for q in QUESTIONS
            if not isinstance(answers.get(q["id"]), dict) or not answers[q["id"]].get("answer")
        ],
        "missing_evidence": [
            q["id"]
            for q in QUESTIONS
            if isinstance(answers.get(q["id"]), dict)
            and answers[q["id"]].get("answer") in ANSWERS
            and answers[q["id"]].get("evidence_status", "Not provided") == "Not provided"
        ],
    }
