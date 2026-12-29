"""Evaluation response validation and candidate ranking."""

from dataclasses import dataclass
from typing import Any


RUBRIC_WEIGHTS = {
    "required_skills_match": 40,
    "relevant_experience": 30,
    "role_responsibilities_match": 20,
    "education_certifications": 10,
}


class EvaluationValidationError(ValueError):
    """Raised when an AI evaluation does not match the expected schema."""


@dataclass(frozen=True)
class ScoreComponent:
    score: int
    evidence: str


@dataclass(frozen=True)
class Evaluation:
    candidate_name: str
    job_fit_score: int
    matching_skills: list[str]
    missing_or_unverified_skills: list[str]
    relevant_experience: str
    strengths: list[str]
    concerns: list[str]
    summary: str
    score_breakdown: dict[str, ScoreComponent]


@dataclass(frozen=True)
class CandidateResult:
    filename: str
    status: str
    evaluation: Evaluation | None = None
    error: str | None = None
    warning: str | None = None


def _required_string(data: dict[str, Any], field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise EvaluationValidationError(f"'{field}' must be a non-empty string.")
    return value.strip()


def _string_list(data: dict[str, Any], field: str) -> list[str]:
    value = data.get(field)
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise EvaluationValidationError(f"'{field}' must be a list of non-empty strings.")
    return [item.strip() for item in value]


def validate_evaluation(data: Any) -> Evaluation:
    """Validate required response fields and enforce the visible scoring rubric."""
    if not isinstance(data, dict):
        raise EvaluationValidationError("The model response must be a JSON object.")

    candidate_name = data.get("candidate_name")
    if not isinstance(candidate_name, str) or not candidate_name.strip():
        raise EvaluationValidationError("'candidate_name' must be a non-empty string.")

    score = data.get("job_fit_score")
    if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 100:
        raise EvaluationValidationError("'job_fit_score' must be an integer from 0 to 100.")

    raw_breakdown = data.get("score_breakdown")
    if not isinstance(raw_breakdown, dict) or set(raw_breakdown) != set(RUBRIC_WEIGHTS):
        raise EvaluationValidationError(
            "'score_breakdown' must include all four rubric areas."
        )

    breakdown: dict[str, ScoreComponent] = {}
    for area, maximum in RUBRIC_WEIGHTS.items():
        component = raw_breakdown[area]
        if not isinstance(component, dict):
            raise EvaluationValidationError(f"'{area}' must include a score and evidence.")
        component_score = component.get("score")
        if (
            isinstance(component_score, bool)
            or not isinstance(component_score, int)
            or not 0 <= component_score <= maximum
        ):
            raise EvaluationValidationError(
                f"'{area}.score' must be an integer from 0 to {maximum}."
            )
        breakdown[area] = ScoreComponent(
            score=component_score,
            evidence=_required_string(component, "evidence"),
        )

    if sum(component.score for component in breakdown.values()) != score:
        raise EvaluationValidationError(
            "'job_fit_score' must equal the sum of the rubric area scores."
        )

    return Evaluation(
        candidate_name=candidate_name.strip(),
        job_fit_score=score,
        matching_skills=_string_list(data, "matching_skills"),
        missing_or_unverified_skills=_string_list(
            data, "missing_or_unverified_skills"
        ),
        relevant_experience=_required_string(data, "relevant_experience"),
        strengths=_string_list(data, "strengths"),
        concerns=_string_list(data, "concerns"),
        summary=_required_string(data, "summary"),
        score_breakdown=breakdown,
    )


def rank_candidates(candidates: list[CandidateResult]) -> list[CandidateResult]:
    """Sort successful evaluations by score, leaving failures at the end."""
    return sorted(
        candidates,
        key=lambda candidate: (
            candidate.evaluation is None,
            -(candidate.evaluation.job_fit_score if candidate.evaluation else 0),
            candidate.filename.casefold(),
        ),
    )


def score_label(score: int) -> str:
    if score >= 75:
        return "Strong match"
    if score >= 50:
        return "Moderate match"
    return "Low match"
