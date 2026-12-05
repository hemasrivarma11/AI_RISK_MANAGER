"""Deterministic snapshot integrity and score-change attribution helpers."""

import hashlib
import json

from app.scoring import FORMULA_VERSION, calculate


def snapshot_hash(snapshot: dict) -> str:
    """Hash canonical JSON so accidental snapshot edits can be detected later."""
    payload = json.dumps(
        snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def reference_hash(reference: str) -> str:
    """Fingerprint a reference without copying a possibly sensitive URL into the snapshot."""
    return hashlib.sha256(reference.encode("utf-8")).hexdigest()


def snapshot_integrity(snapshot: dict | None, expected_hash: str | None) -> str:
    if not snapshot or not expected_hash:
        return "unavailable"
    return "verified" if snapshot_hash(snapshot) == expected_hash else "mismatch"


def _combined_answers(answer_source: dict, evidence_source: dict) -> dict:
    combined = {}
    for qid in set(answer_source) | set(evidence_source):
        a = answer_source.get(qid) or {}
        e = evidence_source.get(qid) or {}
        combined[qid] = {
            "answer": a.get("answer", ""),
            "na_reason": a.get("na_reason", ""),
            "evidence_status": e.get("evidence_status", "Not provided"),
        }
    return combined


def score_change_attribution(
    before_answers: dict,
    after_answers: dict,
    before_impact: int | None,
    before_likelihood: int | None,
    after_impact: int | None,
    after_likelihood: int | None,
    formula_before: str | None,
    formula_after: str | None,
    stored_before: float | None,
    stored_after: float | None,
) -> dict:
    """Use two-factor Shapley attribution for answer values and evidence status.

    Averaging the two possible change orders prevents one category from receiving
    all of the interaction effect when answer and evidence status both change.
    """
    if formula_before != formula_after:
        return {"available": False, "reason": "The assessments used different scoring formulas."}
    if formula_before != FORMULA_VERSION:
        return {
            "available": False,
            "reason": "This app version cannot replay the assessments' historical scoring formula.",
        }

    old_evidence = before_answers
    new_evidence = after_answers
    old_answers = before_answers
    new_answers = after_answers
    score_00 = calculate(_combined_answers(old_answers, old_evidence))["inherent_score"]
    score_10 = calculate(_combined_answers(new_answers, old_evidence))["inherent_score"]
    score_01 = calculate(_combined_answers(old_answers, new_evidence))["inherent_score"]
    score_11 = calculate(_combined_answers(new_answers, new_evidence))["inherent_score"]
    actual_before = score_00
    actual_after = score_11
    if actual_before is None or actual_after is None:
        return {"available": False, "reason": "One assessment has no comparable inherent score."}
    if stored_before is not None and round(actual_before, 1) != round(stored_before, 1):
        return {
            "available": False,
            "reason": "The earlier stored result does not match its saved answers.",
        }
    if stored_after is not None and round(actual_after, 1) != round(stored_after, 1):
        return {
            "available": False,
            "reason": "The later stored result does not match its saved answers.",
        }

    answer_effect = ((score_10 - score_00) + (score_11 - score_01)) / 2
    evidence_effect = ((score_01 - score_00) + (score_11 - score_10)) / 2
    impact_before = (
        before_impact * before_likelihood if before_impact and before_likelihood else None
    )
    impact_after = after_impact * after_likelihood if after_impact and after_likelihood else None
    return {
        "available": True,
        "answer_effect": round(answer_effect, 2),
        "evidence_status_effect": round(evidence_effect, 2),
        "explained_delta": round(actual_after - actual_before, 1),
        "context_score_before": impact_before,
        "context_score_after": impact_after,
        "context_score_delta": (
            impact_after - impact_before
            if impact_before is not None and impact_after is not None
            else None
        ),
        "method": "Two-factor Shapley attribution; averages the two possible change orders.",
        "note": "This explains the scoring formula's output. It does not prove real-world causation.",
    }
