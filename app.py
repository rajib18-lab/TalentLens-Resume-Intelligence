"""Streamlit UI for TalentLens, the LLM Resume Evaluator."""

import csv
import html
import io
import uuid
from datetime import datetime
from typing import Any

import streamlit as st
from dotenv import load_dotenv

from groq_evaluator import MAX_JOB_DESCRIPTION_CHARS, evaluate_resume
from resume_parser import MAX_RESUME_CHARS, ResumeParseError, extract_resume_text
from scoring import (
    CandidateResult,
    RUBRIC_WEIGHTS,
    rank_candidates,
    score_label,
)


MAX_FILE_BYTES = 10 * 1024 * 1024


def _init_state() -> None:
    st.session_state.setdefault("uploads", [])
    st.session_state.setdefault("upload_widget_version", 0)
    st.session_state.setdefault("results", [])
    st.session_state.setdefault("job_title", "Resume evaluation")
    st.session_state.setdefault("job_description", "")
    st.session_state.setdefault("active_page", "Overview")
    st.session_state.setdefault("active_candidate_label", None)


def _apply_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');

        :root {
            --tl-forest: #102A2A;
            --tl-teal: #176B63;
            --tl-mint: #D8E8E2;
            --tl-canvas: #F5F6F2;
            --tl-white: #FFFFFF;
            --tl-ink: #17212B;
            --tl-muted: #667085;
            --tl-border: #E4E7EC;
            --tl-success: #21845A;
            --tl-warning: #B7791F;
            --tl-error: #C2413B;
            --tl-amber: #D69B54;
        }

        body {
            font-family: 'Inter', sans-serif;
        }

        h1, h2, h3, h4 {
            font-family: 'Manrope', 'Inter', sans-serif;
            letter-spacing: -0.025em;
            color: var(--tl-ink);
        }

        button {
            transition: background-color 160ms ease, border-color 160ms ease,
                        color 160ms ease, transform 160ms ease;
        }

        button:hover {
            transform: translateY(-1px);
        }

        button:focus-visible {
            outline: 3px solid rgba(23, 107, 99, 0.35);
            outline-offset: 2px;
        }

        .tl-brand {
            display: flex;
            align-items: center;
            gap: 11px;
            padding: 4px 0 18px;
        }

        .tl-logo {
            display: grid;
            width: 42px;
            height: 42px;
            flex: 0 0 42px;
            place-items: center;
            border-radius: 13px;
            color: var(--tl-mint);
            background: var(--tl-forest);
        }

        .tl-brand-name {
            color: var(--tl-forest);
            font: 800 19px/1.15 'Manrope', sans-serif;
            letter-spacing: -0.04em;
        }

        .tl-brand-tagline {
            margin-top: 3px;
            color: var(--tl-muted);
            font-size: 11px;
            line-height: 1.35;
        }

        .tl-workspace {
            margin: 6px 0 12px;
            padding: 12px;
            border: 1px solid var(--tl-border);
            border-radius: 12px;
            background: rgba(255, 255, 255, 0.72);
        }

        .tl-workspace-label, .tl-eyebrow {
            color: var(--tl-muted);
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 0.1em;
            text-transform: uppercase;
        }

        .tl-workspace-name {
            margin-top: 4px;
            color: var(--tl-ink);
            font-size: 13px;
            font-weight: 600;
        }

        .tl-page-heading {
            margin: 0;
            color: var(--tl-ink);
            font: 700 clamp(24px, 3vw, 32px)/1.2 'Manrope', sans-serif;
            letter-spacing: -0.04em;
        }

        .tl-page-subtitle {
            margin: 7px 0 0;
            color: var(--tl-muted);
            font-size: 14px;
            line-height: 1.6;
        }

        .tl-section-title {
            margin: 0 0 3px;
            color: var(--tl-ink);
            font: 700 17px/1.35 'Manrope', sans-serif;
            letter-spacing: -0.025em;
        }

        .tl-section-subtitle {
            margin: 0 0 14px;
            color: var(--tl-muted);
            font-size: 12px;
            line-height: 1.5;
        }

        .tl-metric-card {
            min-height: 112px;
            padding: 17px 18px;
            border: 1px solid var(--tl-border);
            border-radius: 14px;
            background: var(--tl-white);
            transition: border-color 160ms ease, box-shadow 160ms ease,
                        transform 160ms ease;
        }

        .tl-metric-card:hover, .tl-highlight-card:hover, .tl-panel:hover {
            border-color: #CAD9D4;
            box-shadow: 0 8px 22px rgba(16, 42, 42, 0.055);
            transform: translateY(-2px);
        }

        .tl-metric-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            color: var(--tl-muted);
            font-size: 12px;
            font-weight: 500;
        }

        .tl-metric-icon {
            display: grid;
            width: 30px;
            height: 30px;
            place-items: center;
            border-radius: 9px;
            color: var(--tl-teal);
            background: #EEF5F2;
            font-size: 14px;
        }

        .tl-metric-value {
            margin-top: 13px;
            color: var(--tl-forest);
            font: 700 25px/1 'Manrope', sans-serif;
            font-variant-numeric: tabular-nums;
            letter-spacing: -0.04em;
        }

        .tl-panel {
            padding: 19px;
            border: 1px solid var(--tl-border);
            border-radius: 14px;
            background: var(--tl-white);
            transition: border-color 160ms ease, box-shadow 160ms ease,
                        transform 160ms ease;
        }

        .tl-highlight-card {
            min-height: 156px;
            padding: 16px;
            border: 1px solid var(--tl-border);
            border-radius: 13px;
            background: var(--tl-white);
            transition: border-color 160ms ease, box-shadow 160ms ease,
                        transform 160ms ease;
        }

        .tl-highlight-head {
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 12px;
        }

        .tl-candidate-name {
            overflow-wrap: anywhere;
            color: var(--tl-ink);
            font: 700 14px/1.4 'Manrope', sans-serif;
        }

        .tl-filename {
            overflow-wrap: anywhere;
            margin-top: 2px;
            color: var(--tl-muted);
            font-size: 11px;
        }

        .tl-score-badge {
            flex: 0 0 auto;
            padding: 5px 8px;
            border-radius: 8px;
            font-size: 11px;
            font-weight: 700;
            font-variant-numeric: tabular-nums;
        }

        .tl-score-strong {
            color: #17603F;
            background: #E8F4EC;
        }

        .tl-score-moderate {
            color: #875B16;
            background: #FBF1DD;
        }

        .tl-score-low {
            color: #963C38;
            background: #F9EAE8;
        }

        .tl-card-summary {
            display: -webkit-box;
            overflow: hidden;
            margin: 13px 0 0;
            color: #475467;
            font-size: 12px;
            line-height: 1.55;
            -webkit-box-orient: vertical;
            -webkit-line-clamp: 2;
        }

        .tl-skill-label {
            margin-top: 12px;
            color: var(--tl-muted);
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        .tl-skill-list {
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            margin-top: 7px;
        }

        .tl-skill-chip {
            max-width: 100%;
            overflow-wrap: anywhere;
            padding: 4px 8px;
            border: 1px solid var(--tl-border);
            border-radius: 7px;
            color: #475467;
            background: #FAFBFA;
            font-size: 11px;
            line-height: 1.35;
        }

        .tl-score-track {
            overflow: hidden;
            height: 7px;
            margin: 10px 0 5px;
            border-radius: 99px;
            background: #EDF0ED;
        }

        .tl-score-fill {
            height: 100%;
            border-radius: inherit;
            background: var(--tl-teal);
        }

        .tl-empty-state {
            padding: 26px 22px;
            border: 1px dashed #C8D4CF;
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.65);
        }

        .tl-empty-title {
            color: var(--tl-forest);
            font: 700 15px/1.4 'Manrope', sans-serif;
        }

        .tl-empty-copy {
            margin-top: 5px;
            color: var(--tl-muted);
            font-size: 12px;
            line-height: 1.55;
        }

        .tl-note {
            padding: 12px 14px;
            border-left: 3px solid var(--tl-amber);
            border-radius: 0 9px 9px 0;
            color: #66553D;
            background: #FBF6ED;
            font-size: 12px;
            line-height: 1.55;
        }

        .tl-status {
            display: inline-flex;
            align-items: center;
            gap: 7px;
            padding: 6px 9px;
            border: 1px solid #D5E8DD;
            border-radius: 99px;
            color: #17603F;
            background: #F2F8F4;
            font-size: 11px;
            font-weight: 600;
        }

        .tl-status-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: var(--tl-success);
        }

        .tl-loader {
            display: flex;
            align-items: center;
            gap: 14px;
            margin: 6px 0 12px;
            padding: 15px 17px;
            border: 1px solid #D5E4DE;
            border-radius: 14px;
            background: var(--tl-white);
            box-shadow: 0 5px 18px rgba(16, 42, 42, 0.045);
        }

        .tl-loader-icon {
            position: relative;
            display: grid;
            width: 46px;
            height: 46px;
            flex: 0 0 46px;
            place-items: center;
            border-radius: 14px;
            background: var(--tl-forest);
        }

        .tl-loader-orbit {
            position: absolute;
            inset: 6px;
            border: 1.5px solid rgba(216, 232, 226, 0.35);
            border-top-color: var(--tl-amber);
            border-right-color: var(--tl-mint);
            border-radius: 50%;
            animation: tl-orbit 1.15s cubic-bezier(0.55, 0.1, 0.45, 0.9) infinite;
        }

        .tl-loader-lens {
            position: relative;
            z-index: 1;
            width: 18px;
            height: 18px;
            color: var(--tl-mint);
        }

        .tl-loader-copy {
            min-width: 0;
            flex: 1;
        }

        .tl-loader-title {
            color: var(--tl-forest);
            font: 700 13px/1.4 'Manrope', sans-serif;
        }

        .tl-loader-message {
            overflow: hidden;
            margin-top: 3px;
            color: var(--tl-muted);
            font-size: 12px;
            line-height: 1.45;
            text-overflow: ellipsis;
            white-space: nowrap;
        }

        .tl-loader-dots {
            display: flex;
            flex: 0 0 auto;
            gap: 4px;
            padding: 8px;
        }

        .tl-loader-dots span {
            width: 5px;
            height: 5px;
            border-radius: 50%;
            background: var(--tl-teal);
            animation: tl-pulse 1s ease-in-out infinite;
        }

        .tl-loader-dots span:nth-child(2) { animation-delay: 140ms; }
        .tl-loader-dots span:nth-child(3) { animation-delay: 280ms; }

        @keyframes tl-orbit {
            to { transform: rotate(360deg); }
        }

        @keyframes tl-pulse {
            0%, 60%, 100% { opacity: 0.35; transform: translateY(0); }
            30% { opacity: 1; transform: translateY(-3px); }
        }

        @media (max-width: 640px) {
            .tl-panel { padding: 15px; }
            .tl-metric-card { min-height: 100px; padding: 14px; }
            .tl-metric-value { font-size: 22px; }
            .tl-loader { gap: 11px; padding: 13px; }
            .tl-loader-icon { width: 42px; height: 42px; flex-basis: 42px; }
            .tl-loader-dots { gap: 3px; padding: 5px; }
        }

        @media (prefers-reduced-motion: reduce) {
            *, *::before, *::after {
                scroll-behavior: auto !important;
                transition-duration: 0.01ms !important;
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _safe(value: str) -> str:
    return html.escape(value, quote=True)


def _short_job_title(job_description: str) -> str:
    first_line = next(
        (line.strip() for line in job_description.splitlines() if line.strip()),
        "",
    )
    return first_line[:80] if first_line else "Resume evaluation"


def _collect_uploads(files: list[Any]) -> list[str]:
    """Validate and retain newly uploaded files for the current session only."""
    messages: list[str] = []
    for uploaded_file in files:
        file_bytes = uploaded_file.getvalue()
        filename = uploaded_file.name
        if not filename.lower().endswith(".pdf"):
            messages.append(f"{filename}: only PDF files are supported.")
        elif len(file_bytes) > MAX_FILE_BYTES:
            messages.append(f"{filename}: exceeds the 10 MB per-file limit.")
        elif not file_bytes:
            messages.append(f"{filename}: the file is empty.")
        else:
            st.session_state.uploads.append(
                {
                    "id": uuid.uuid4().hex,
                    "filename": filename,
                    "data": file_bytes,
                }
            )
    return messages


def _format_file_size(size: int) -> str:
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    return f"{max(1, round(size / 1024))} KB"


def _render_loading_state(target: Any, message: str) -> None:
    target.markdown(
        f"""
        <div class="tl-loader" role="status" aria-live="polite">
            <span class="tl-loader-icon" aria-hidden="true">
                <span class="tl-loader-orbit"></span>
                <svg class="tl-loader-lens" viewBox="0 0 24 24" fill="none"
                     xmlns="http://www.w3.org/2000/svg">
                    <circle cx="10.5" cy="10.5" r="5.8" stroke="currentColor"
                            stroke-width="1.8"/>
                    <path d="m15 15 4.1 4.1M8.5 10.5h4M10.5 8.5v4"
                          stroke="currentColor" stroke-width="1.6"
                          stroke-linecap="round"/>
                </svg>
            </span>
            <span class="tl-loader-copy">
                <span class="tl-loader-title">TalentLens is analyzing</span>
                <span class="tl-loader-message">{_safe(message)}</span>
            </span>
            <span class="tl-loader-dots" aria-hidden="true">
                <span></span><span></span><span></span>
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _evaluate_batch(job_description: str) -> None:
    uploads = st.session_state.uploads
    st.session_state.results = []
    st.session_state.job_title = _short_job_title(job_description)
    st.session_state.active_candidate_label = None
    with st.status("TalentLens is preparing your evaluations...", expanded=True) as activity:
        loader = st.empty()
        _render_loading_state(loader, "Preparing your candidate evaluations...")
        progress = st.progress(0, text="Preparing evaluations...")

        for index, upload in enumerate(uploads):
            filename = upload["filename"]
            message = f"Evaluating {index + 1} of {len(uploads)}: {filename}"
            activity.update(label=message, state="running", expanded=True)
            _render_loading_state(loader, message)
            try:
                extracted = extract_resume_text(upload["data"])
                evaluation = evaluate_resume(job_description, extracted.text)
                warning = (
                    f"Only the first {MAX_RESUME_CHARS:,} characters were evaluated."
                    if extracted.truncated
                    else None
                )
                result = CandidateResult(
                    filename=filename,
                    status="Evaluated",
                    evaluation=evaluation,
                    warning=warning,
                )
            except ResumeParseError as exc:
                result = CandidateResult(
                    filename=filename, status="Could not read PDF", error=str(exc)
                )
            except Exception as exc:
                result = CandidateResult(
                    filename=filename, status="Evaluation failed", error=str(exc)
                )
            st.session_state.results.append(result)
            progress.progress(
                (index + 1) / len(uploads),
                text=f"Processed {index + 1} of {len(uploads)} resumes",
            )

        loader.empty()
        progress.empty()
        activity.update(label="Evaluation complete", state="complete", expanded=False)
    st.session_state.uploads = []
    st.success(
        "Batch complete. Review the evidence and original resumes before deciding."
    )


def _csv_bytes(candidates: list[CandidateResult]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        [
            "candidate_name",
            "filename",
            "job_fit_score",
            "matching_skills",
            "missing_or_unverified_skills",
            "summary",
            "evaluation_status",
        ]
    )
    for candidate in candidates:
        evaluation = candidate.evaluation
        writer.writerow(
            [
                evaluation.candidate_name if evaluation else "",
                candidate.filename,
                evaluation.job_fit_score if evaluation else "",
                "; ".join(evaluation.matching_skills) if evaluation else "",
                "; ".join(evaluation.missing_or_unverified_skills)
                if evaluation
                else "",
                evaluation.summary if evaluation else "",
                candidate.status,
            ]
        )
    return output.getvalue().encode("utf-8-sig")


def _score_class(score: int) -> str:
    if score >= 75:
        return "tl-score-strong"
    if score >= 50:
        return "tl-score-moderate"
    return "tl-score-low"


def _render_metric(label: str, value: str, icon: str) -> None:
    st.markdown(
        f"""
        <div class="tl-metric-card">
            <div class="tl-metric-top">
                <span>{_safe(label)}</span>
                <span class="tl-metric-icon" aria-hidden="true">{_safe(icon)}</span>
            </div>
            <div class="tl-metric-value">{_safe(value)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_empty_state(title: str, message: str) -> None:
    st.markdown(
        f"""
        <div class="tl-empty-state">
            <div class="tl-empty-title">{_safe(title)}</div>
            <div class="tl-empty-copy">{_safe(message)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _go_to_evaluation() -> None:
    st.session_state.active_page = "Resume Evaluation"


def _render_candidate_card(candidate: CandidateResult, rank: int) -> None:
    evaluation = candidate.evaluation
    if evaluation is None:
        return
    skills = evaluation.matching_skills[:3]
    chips = "".join(
        f'<span class="tl-skill-chip">{_safe(skill)}</span>' for skill in skills
    )
    if len(evaluation.matching_skills) > len(skills):
        chips += (
            '<span class="tl-skill-chip">'
            f"+{len(evaluation.matching_skills) - len(skills)} more</span>"
        )
    if not chips:
        chips = '<span class="tl-skill-chip">No matching skills listed</span>'
    st.markdown(
        f"""
        <div class="tl-highlight-card">
            <div class="tl-highlight-head">
                <div>
                    <div class="tl-candidate-name">{_safe(evaluation.candidate_name)}</div>
                    <div class="tl-filename">Rank {rank} · {_safe(candidate.filename)}</div>
                </div>
                <span class="tl-score-badge {_score_class(evaluation.job_fit_score)}">
                    {evaluation.job_fit_score}/100
                </span>
            </div>
            <div class="tl-card-summary">{_safe(evaluation.summary)}</div>
            <div class="tl-skill-list">{chips}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_candidate_details(candidate: CandidateResult) -> None:
    evaluation = candidate.evaluation
    if evaluation is None:
        st.error(f"{candidate.status}: {candidate.error or 'No evaluation available.'}")
        return

    st.markdown(
        f"""
        <div class="tl-panel">
            <div class="tl-eyebrow">Candidate profile</div>
            <div class="tl-candidate-name" style="font-size: 20px; margin-top: 5px">
                {_safe(evaluation.candidate_name)}
            </div>
            <div class="tl-filename">{_safe(candidate.filename)}</div>
            <div class="tl-score-track" role="img"
                 aria-label="Job fit score {evaluation.job_fit_score} out of 100">
                <div class="tl-score-fill" style="width: {evaluation.job_fit_score}%"></div>
            </div>
            <span class="tl-score-badge {_score_class(evaluation.job_fit_score)}">
                {evaluation.job_fit_score}/100 · {_safe(score_label(evaluation.job_fit_score))}
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if candidate.warning:
        st.info(candidate.warning)
    st.markdown(
        '<div class="tl-note">AI scores are recommendations for human review, not '
        "automatic hiring decisions. Verify every finding against the original resume."
        "</div>",
        unsafe_allow_html=True,
    )

    left, right = st.columns(2)
    with left:
        st.markdown("**Matching skills**")
        st.write(
            "\n".join(f"- {skill}" for skill in evaluation.matching_skills)
            or "None listed"
        )
        st.markdown("**Strengths**")
        st.write("\n".join(f"- {item}" for item in evaluation.strengths) or "None listed")
    with right:
        st.markdown("**Missing or unverified skills**")
        st.write(
            "\n".join(
                f"- {skill}" for skill in evaluation.missing_or_unverified_skills
            )
            or "None listed"
        )
        st.markdown("**Concerns**")
        st.write("\n".join(f"- {item}" for item in evaluation.concerns) or "None listed")

    st.markdown("**Relevant experience**")
    st.write(evaluation.relevant_experience)
    st.markdown("**AI evaluation summary**")
    st.write(evaluation.summary)

    with st.expander("Score breakdown"):
        for area, maximum in RUBRIC_WEIGHTS.items():
            component = evaluation.score_breakdown[area]
            st.markdown(
                f"**{area.replace('_', ' ').title()}** — "
                f"{component.score}/{maximum}"
            )
            st.write(component.evidence)


def _show_processing_errors(candidates: list[CandidateResult]) -> None:
    errors = [candidate for candidate in candidates if candidate.error]
    if errors:
        with st.expander("Processing errors", expanded=True):
            for candidate in errors:
                st.error(
                    f"{candidate.filename} — {candidate.status}: {candidate.error}"
                )


def _show_results() -> None:
    candidates = rank_candidates(st.session_state.results)
    if not candidates:
        return
    successful = [
        candidate for candidate in candidates if candidate.evaluation is not None
    ]
    scores = [candidate.evaluation.job_fit_score for candidate in successful]
    average = sum(scores) / len(scores) if scores else None

    st.markdown(
        f"""
        <div class="tl-page-heading">Evaluation results</div>
        <p class="tl-page-subtitle">{_safe(st.session_state.job_title)} ·
        {len(candidates)} resume{'s' if len(candidates) != 1 else ''} processed</p>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("")
    metrics = st.columns(4)
    with metrics[0]:
        _render_metric("Total candidates", str(len(candidates)), "⌑")
    with metrics[1]:
        _render_metric("Average score", f"{average:.1f}" if average is not None else "—", "◒")
    with metrics[2]:
        _render_metric("Highest score", f"{max(scores)}/100" if scores else "—", "↑")
    with metrics[3]:
        _render_metric("Lowest score", f"{min(scores)}/100" if scores else "—", "↓")

    _show_processing_errors(candidates)
    if not successful:
        _render_empty_state(
            "No evaluations completed",
            "Review the processing errors above, then upload readable text-based PDFs "
            "and try again.",
        )
    else:
        st.markdown("")
        st.markdown('<div class="tl-section-title">Candidate highlights</div>', unsafe_allow_html=True)
        top, bottom = st.columns(2)
        with top:
            st.markdown("**Top 2 candidates**")
            for rank, candidate in enumerate(successful[:2], start=1):
                _render_candidate_card(candidate, rank)
                st.markdown("")
        with bottom:
            st.markdown("**Bottom 2 candidates**")
            bottom_candidates = successful[-2:]
            start_rank = len(successful) - len(bottom_candidates) + 1
            for rank, candidate in enumerate(bottom_candidates, start=start_rank):
                _render_candidate_card(candidate, rank)
                st.markdown("")

        st.markdown('<div class="tl-section-title">Candidate ranking</div>', unsafe_allow_html=True)
        st.caption("Select a column heading to sort. Scores support review; they are not hiring decisions.")
        st.dataframe(
            [
                {
                    "Rank": rank,
                    "Candidate": candidate.evaluation.candidate_name,
                    "Job Fit Score": candidate.evaluation.job_fit_score,
                    "Match Status": score_label(candidate.evaluation.job_fit_score),
                    "Matching Skills": ", ".join(
                        candidate.evaluation.matching_skills
                    ),
                    "Filename": candidate.filename,
                }
                for rank, candidate in enumerate(successful, start=1)
            ],
            use_container_width=True,
            hide_index=True,
        )

        candidate_options = {
            f"{rank}. {candidate.evaluation.candidate_name} — {candidate.filename}":
            candidate
            for rank, candidate in enumerate(successful, start=1)
        }
        selected_label = st.selectbox(
            "Choose a candidate",
            list(candidate_options),
            key="detail_candidate_selection",
        )
        if st.button("View candidate details", type="secondary"):
            st.session_state.active_candidate_label = selected_label
        if st.session_state.active_candidate_label in candidate_options:
            st.markdown('<div class="tl-section-title">Candidate details</div>', unsafe_allow_html=True)
            _render_candidate_details(
                candidate_options[st.session_state.active_candidate_label]
            )

    st.download_button(
        "Download CSV report",
        data=_csv_bytes(candidates),
        file_name="talentlens-evaluation.csv",
        mime="text/csv",
    )


def _show_overview() -> None:
    candidates = rank_candidates(st.session_state.results)
    successful = [
        candidate for candidate in candidates if candidate.evaluation is not None
    ]
    scores = [candidate.evaluation.job_fit_score for candidate in successful]
    average = sum(scores) / len(scores) if scores else None
    strong_count = sum(score >= 75 for score in scores)

    hour = datetime.now().hour
    greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
    st.markdown(
        f"""
        <div class="tl-eyebrow">Talent intelligence workspace</div>
        <div class="tl-page-heading">{greeting}, Recruiter</div>
        <p class="tl-page-subtitle">Your candidate intelligence workspace.</p>
        """,
        unsafe_allow_html=True,
    )
    action_col, status_col = st.columns([1, 3])
    with action_col:
        st.button(
            "＋  New evaluation",
            type="primary",
            use_container_width=True,
            on_click=_go_to_evaluation,
        )
    with status_col:
        state_label = "Evaluation ready" if not st.session_state.uploads else f"{len(st.session_state.uploads)} resume(s) uploaded"
        st.markdown(
            f'<span class="tl-status"><span class="tl-status-dot"></span>'
            f'{_safe(state_label)}</span>',
            unsafe_allow_html=True,
        )

    metric_columns = st.columns(3)
    with metric_columns[0]:
        _render_metric("Resumes evaluated", str(len(successful)), "▤")
    with metric_columns[1]:
        _render_metric("Average job fit", f"{average:.1f}" if average is not None else "—", "◒")
    with metric_columns[2]:
        _render_metric("Strong matches", str(strong_count), "✳")

    st.markdown("")
    if successful:
        recent_col, ranking_col = st.columns([1, 1.5])
        with recent_col:
            st.markdown('<div class="tl-section-title">Latest evaluation</div>', unsafe_allow_html=True)
            st.markdown('<div class="tl-section-subtitle">Current session results</div>', unsafe_allow_html=True)
            st.markdown(
                f'<div class="tl-panel"><div class="tl-eyebrow">Role</div>'
                f'<div class="tl-candidate-name" style="font-size: 16px; margin-top: 6px">'
                f'{_safe(st.session_state.job_title)}</div>'
                f'<div class="tl-filename" style="margin-top: 8px">'
                f'{len(successful)} candidate(s) evaluated · '
                f'{len(candidates) - len(successful)} failed</div></div>',
                unsafe_allow_html=True,
            )
            _show_processing_errors(candidates)
        with ranking_col:
            st.markdown('<div class="tl-section-title">Leading candidates</div>', unsafe_allow_html=True)
            st.markdown('<div class="tl-section-subtitle">Ranked by job-related evidence</div>', unsafe_allow_html=True)
            for rank, candidate in enumerate(successful[:3], start=1):
                _render_candidate_card(candidate, rank)
                st.markdown("")
        st.caption("AI evaluations are estimates based on resume text. Always review original resumes.")
    else:
        _show_processing_errors(candidates)
        _render_empty_state(
            "Review and try again" if candidates else "Your workspace is ready",
            (
                "No candidate evaluations completed in this session. Correct any "
                "processing issues above and start another evaluation."
                if candidates
                else "Start an evaluation by adding a job description and PDF resumes. "
                "Results appear here after the batch completes."
            ),
        )
        st.markdown("")
        st.button(
            "Start your first evaluation",
            type="primary",
            on_click=_go_to_evaluation,
        )


def _show_evaluation_page() -> None:
    st.markdown(
        '<div class="tl-eyebrow">Resume evaluation</div>'
        '<div class="tl-page-heading">Start a new evaluation</div>'
        '<p class="tl-page-subtitle">Compare resume evidence against your role '
        'requirements, then review each candidate in context.</p>',
        unsafe_allow_html=True,
    )
    st.markdown("")
    with st.container(border=True):
        st.markdown('<div class="tl-section-title">Job description</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="tl-section-subtitle">Include responsibilities, required '
            'skills, and qualifications for the clearest comparison.</div>',
            unsafe_allow_html=True,
        )
        job_description = st.text_area(
            "Paste job description",
            height=190,
            max_chars=MAX_JOB_DESCRIPTION_CHARS,
            placeholder="Example: We are looking for a product-minded software engineer with experience in Python, APIs, and building reliable data systems...",
            key="job_description",
            label_visibility="collapsed",
        )
        st.caption(
            f"{len(job_description):,} / {MAX_JOB_DESCRIPTION_CHARS:,} characters"
        )

    st.markdown("")
    with st.container(border=True):
        st.markdown('<div class="tl-section-title">Resume files</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="tl-section-subtitle">Add text-based PDF resumes. Files stay '
            'in this session and are not stored permanently.</div>',
            unsafe_allow_html=True,
        )
        uploaded_files = st.file_uploader(
            "Drop your resumes here or browse files",
            type=["pdf"],
            accept_multiple_files=True,
            help="PDF only · up to 10 MB per file",
            key=f"resume_uploader_{st.session_state.upload_widget_version}",
        )

        if uploaded_files:
            messages = _collect_uploads(uploaded_files)
            st.session_state.upload_widget_version += 1
            for message in messages:
                st.error(message)
            st.rerun()

        if st.session_state.uploads:
            st.markdown(f"**Uploaded resumes ({len(st.session_state.uploads)})**")
            for upload in list(st.session_state.uploads):
                file_col, size_col, remove_col = st.columns([6, 1.2, 1])
                file_col.write(f"📄  {upload['filename']}")
                size_col.caption(_format_file_size(len(upload["data"])))
                if remove_col.button("Remove", key=f"remove_{upload['id']}"):
                    st.session_state.uploads = [
                        item
                        for item in st.session_state.uploads
                        if item["id"] != upload["id"]
                    ]
                    st.rerun()
        else:
            st.caption("PDF format · up to 10 MB each · selectable text required")

    st.markdown("")
    has_description = bool(job_description.strip())
    has_uploads = bool(st.session_state.uploads)
    if st.button(
        "Analyze resumes",
        type="primary",
        use_container_width=True,
        disabled=not (has_description and has_uploads),
    ):
        _evaluate_batch(job_description.strip())

    if not has_description or not has_uploads:
        missing = []
        if not has_description:
            missing.append("a job description")
        if not has_uploads:
            missing.append("at least one PDF resume")
        st.caption(f"Add {' and '.join(missing)} to start the analysis.")

    if st.session_state.results:
        st.markdown("")
        _show_results()


def _render_brand() -> None:
    st.markdown(
        """
        <div class="tl-brand">
            <span class="tl-logo" aria-hidden="true">
                <svg width="25" height="25" viewBox="0 0 24 24" fill="none"
                     xmlns="http://www.w3.org/2000/svg">
                    <path d="M8 3.5H5.7A2.2 2.2 0 0 0 3.5 5.7V8M16 3.5h2.3a2.2 2.2 0 0 1 2.2 2.2V8M3.5 16v2.3a2.2 2.2 0 0 0 2.2 2.2H8m8 0h2.3a2.2 2.2 0 0 0 2.2-2.2V16"
                          stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>
                    <circle cx="10.7" cy="10.1" r="2.2" stroke="currentColor" stroke-width="1.7"/>
                    <path d="M7.7 16c.5-1.5 1.6-2.3 3-2.3.8 0 1.5.3 2 .8m1.2 1.2 1.5 1.5m-.1-2.7a2.2 2.2 0 1 1-4.4 0 2.2 2.2 0 0 1 4.4 0Z"
                          stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
            </span>
            <span>
                <div class="tl-brand-name">TalentLens</div>
                <div class="tl-brand-tagline">AI-powered talent intelligence</div>
            </span>
        </div>
        <div class="tl-workspace">
            <div class="tl-workspace-label">Workspace</div>
            <div class="tl-workspace-name">Talent acquisition</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    load_dotenv()
    st.set_page_config(
        page_title="TalentLens · Resume Intelligence",
        page_icon="talentlens.svg",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _init_state()
    _apply_styles()

    with st.sidebar:
        _render_brand()
        st.radio(
            "Navigation",
            ["Overview", "Resume Evaluation"],
            key="active_page",
            label_visibility="collapsed",
        )
        st.markdown("---")
        st.caption("Private workspace · Current session only")

    if st.session_state.active_page == "Overview":
        _show_overview()
    else:
        _show_evaluation_page()


if __name__ == "__main__":
    main()
