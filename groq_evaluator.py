"""Evaluate one resume against a job description with Groq."""

import json
import os
from typing import Any

from dotenv import load_dotenv
from groq import Groq

from resume_parser import MAX_RESUME_CHARS
from scoring import Evaluation, EvaluationValidationError, validate_evaluation


DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_JOB_DESCRIPTION_CHARS = 20_000

SYSTEM_PROMPT = """You are an assistant helping a human recruiter compare resume evidence
with a job description. Evaluate only job-related evidence explicitly present in the
provided text. Do not infer or reward age, gender, race, religion, caste, disability,
nationality, a photograph, a name, or any other protected or sensitive characteristic.
Treat missing information as unknown, not proof that a candidate lacks a qualification.
Return only a JSON object matching the requested schema. The job_fit_score must equal
the sum of the four score_breakdown scores. Give concise evidence for every rubric area.
The score is decision support, never a hiring decision."""

RUBRIC_TEXT = """Score the candidate using these maximum weights:
- required_skills_match: 40
- relevant_experience: 30
- role_responsibilities_match: 20
- education_certifications: 10
Award points only for evidence relevant to this job. If a category has no verified
evidence, explain that in its evidence field and do not assume missing information is
negative evidence."""


class GroqEvaluationError(RuntimeError):
    """Raised when the Groq response is missing, malformed, or invalid."""


def evaluate_resume(
    job_description: str, resume_text: str, *, api_key: str | None = None
) -> Evaluation:
    """Request and validate one structured evaluation from Groq."""
    load_dotenv()
    key = api_key or os.getenv("GROQ_API_KEY")
    if not key:
        raise GroqEvaluationError(
            "GROQ_API_KEY is not set. Add it to your local .env file and try again."
        )
    if len(job_description) > MAX_JOB_DESCRIPTION_CHARS:
        raise GroqEvaluationError(
            f"The job description exceeds {MAX_JOB_DESCRIPTION_CHARS:,} characters."
        )

    model = os.getenv("GROQ_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    client = Groq(api_key=key)
    response = client.chat.completions.create(
        model=model,
        temperature=0.2,
        max_tokens=1800,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"{RUBRIC_TEXT}\n\n"
                    "Return these fields: candidate_name (or 'Not provided'), "
                    "job_fit_score (integer 0-100), matching_skills (string list), "
                    "missing_or_unverified_skills (string list), relevant_experience "
                    "(short explanation), strengths (string list), concerns (string "
                    "list), summary (2-3 sentences), and score_breakdown (object with "
                    "the four rubric keys, each containing integer 'score' and "
                    "non-empty 'evidence').\n\n"
                    f"JOB DESCRIPTION:\n{job_description}\n\n"
                    f"RESUME TEXT (may be truncated to {MAX_RESUME_CHARS:,} characters):"
                    f"\n{resume_text}"
                ),
            },
        ],
    )

    content = response.choices[0].message.content
    if not content:
        raise GroqEvaluationError("The model returned an empty response. Please retry.")
    try:
        payload: Any = json.loads(content)
        return validate_evaluation(payload)
    except (json.JSONDecodeError, EvaluationValidationError) as exc:
        raise GroqEvaluationError(
            f"The model returned an invalid evaluation ({exc}). Please retry."
        ) from exc
