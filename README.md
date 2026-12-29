# TalentLens-Resume-Intelligence

TalentLens — AI Resume Evaluator

A local Streamlit application for comparing PDF resumes against a job description.
TalentLens provides a focused recruiter workspace, candidate ranking, evidence
details, and CSV export while keeping the evaluation workflow in Streamlit.
Evaluation results are limited to the current session; there is no persistent
history or settings page.

An AI score is an estimate based on extracted text, not an objective measure or a
hiring decision. Review the original resume and verify every finding.

## Requirements

- Python 3.10 or newer
- A Groq API key

## Setup

From this folder, create and activate a virtual environment, install dependencies,
and copy the example environment file:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set `GROQ_API_KEY` to your key. The model can be changed with
`GROQ_MODEL`; the default is `llama-3.3-70b-versatile`. Keep `.env` private; it is
excluded from Git.

## Run

```powershell
streamlit run app.py
```

Paste one job description, upload PDF resumes (up to 10 MB each), and select
**Analyze resumes**. Each resume is processed independently, so a failed PDF or
API call does not stop the batch. Extracted resume text is limited to 40,000
characters per file and is not stored in the results or CSV.

## Test

```powershell
python -m unittest discover -s tests -v
```

Tests exercise PDF text extraction, unreadable/empty PDFs, rubric validation, and
candidate ranking without requiring a Groq API key.
