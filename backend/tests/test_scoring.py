from app.questionnaire import QUESTIONS
from app.scoring import calculate, severity


def test_severity_thresholds():
    assert severity(0) == "Low"
    assert severity(19.9) == "Low"
    assert severity(20) == "Moderate"
    assert severity(39.9) == "Moderate"
    assert severity(40) == "High"
    assert severity(60) == "Very High"
    assert severity(80) == "Critical"


def test_empty_assessment_does_not_claim_low_risk():
    result = calculate({})
    assert result["inherent_score"] is None
    assert result["inherent_severity"] == "Not Assessed"
    assert result["answered_questions"] == 0
    assert result["confidence"] == 0


def test_unknown_and_unreviewed_evidence_increase_gap_and_lower_confidence():
    question = QUESTIONS[0]
    result = calculate({question["id"]: {"answer": "Unknown", "evidence_status": "Not provided"}})
    assert result["domain_scores"][question["domain"]]["score"] == 90.0
    assert result["evidence_coverage"] == 0
    assert result["missing_evidence"] == [question["id"]]


def test_not_applicable_domain_is_not_scored():
    answers = {
        q["id"]: {"answer": "Not applicable", "na_reason": "Recorded reason"}
        for q in QUESTIONS
        if q["domain"] == "security"
    }
    result = calculate(answers)
    assert result["domain_scores"]["security"]["score"] is None
    assert result["domain_scores"]["security"]["severity"] == "Not Assessed"


def test_same_assessment_answers_have_same_scores():
    inputs = {
        q["id"]: {"answer": "Partial", "evidence_status": "Provided-unverified"} for q in QUESTIONS
    }
    assert calculate(inputs) == calculate(inputs)
