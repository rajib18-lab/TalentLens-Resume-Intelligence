import unittest

from scoring import (
    CandidateResult,
    EvaluationValidationError,
    RUBRIC_WEIGHTS,
    rank_candidates,
    score_label,
    validate_evaluation,
)


def valid_payload() -> dict:
    component_scores = {
        "required_skills_match": 35,
        "relevant_experience": 25,
        "role_responsibilities_match": 15,
        "education_certifications": 8,
    }
    return {
        "candidate_name": "Avery Candidate",
        "job_fit_score": sum(component_scores.values()),
        "matching_skills": ["Python"],
        "missing_or_unverified_skills": ["Cloud operations"],
        "relevant_experience": "Built production data tools.",
        "strengths": ["Relevant projects"],
        "concerns": ["Limited cloud evidence"],
        "summary": "Relevant experience. Verify cloud skills.",
        "score_breakdown": {
            area: {"score": score, "evidence": "Evidence from resume."}
            for area, score in component_scores.items()
        },
    }


class ScoringTests(unittest.TestCase):
    def test_validates_score_and_rubric_sum(self) -> None:
        result = validate_evaluation(valid_payload())

        self.assertEqual(result.job_fit_score, 83)
        self.assertEqual(set(result.score_breakdown), set(RUBRIC_WEIGHTS))

    def test_rejects_rubric_sum_mismatch(self) -> None:
        payload = valid_payload()
        payload["job_fit_score"] = 82

        with self.assertRaisesRegex(EvaluationValidationError, "sum"):
            validate_evaluation(payload)

    def test_ranks_successful_results_before_failures(self) -> None:
        lower = CandidateResult("lower.pdf", "Evaluated", validate_evaluation({
            **valid_payload(),
            "job_fit_score": 83,
        }))
        higher_payload = valid_payload()
        higher_payload["score_breakdown"]["required_skills_match"]["score"] = 40
        higher_payload["job_fit_score"] = 88
        higher = CandidateResult("higher.pdf", "Evaluated", validate_evaluation(higher_payload))
        failure = CandidateResult("broken.pdf", "Evaluation failed", error="API error")

        ranked = rank_candidates([failure, lower, higher])

        self.assertEqual([candidate.filename for candidate in ranked], [
            "higher.pdf",
            "lower.pdf",
            "broken.pdf",
        ])

    def test_score_labels(self) -> None:
        self.assertEqual(score_label(75), "Strong match")
        self.assertEqual(score_label(50), "Moderate match")
        self.assertEqual(score_label(49), "Low match")


if __name__ == "__main__":
    unittest.main()
