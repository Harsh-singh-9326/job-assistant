# Autonomous AI Job Search, Resume Optimization & Job Application Agent

A production-ready, autonomous recruitment assistant designed to manage the complete job-search lifecycle: independently discovering opportunities across multi-channel job boards and Apify actors, performing deep AI compatibility scoring against verified candidate profiles, optimizing ATS-compliant resumes and cover letters with strict anti-hallucination guarantees, orchestrating browser application workflows with human-in-the-loop approval gates, and executing personalized recruiter outreach.

---

## Architecture Overview

```
                      +---------------------------------------+
                      |          Autonomous Agent             |
                      |  (09:00 AM / 14:00 PM / 18:00 PM)    |
                      +-------------------+-------------------+
                                          |
        +---------------------------------+--------------------------------+
        |                                 |                                |
        v                                 v                                v
+-------------------+           +-------------------+            +-------------------+
| 1. Discovery Engine|          | 2. AI Matching    |            | 3. Application &  |
| - LinkedIn Jobs   |           | - 0-100 Matrix    |            |    Outreach       |
| - Indeed / Naukri |---------->| - AWS/Linux Focus |----------->| - Playwright Bot  |
| - Wellfound       |           | - Transferable    |            | - Human Approval  |
| - Apify Actors    |           |   Skills Mapping  |            | - Email & LinkedIn|
+-------------------+           +-------------------+            +-------------------+
        |                                 |                                |
        +---------------------------------+--------------------------------+
                                          |
                                          v
                      +---------------------------------------+
                      |  Central Dashboard (Next.js 14)       |
                      |  - 13 Full Management Views           |
                      |  - Real-time Pipeline & Metrics       |
                      +---------------------------------------+
```

---

## Key Capabilities

### 1. Resume Intelligence & Profile Engine
- **Multi-modal Parsing**: Upload PDF or DOCX resumes; extracts contact details, verified skills, employment history, and education.
- **Target Role Discovery**: Auto-detects primary and transferable cloud infrastructure domains (AWS Cloud Engineer, DevOps Engineer, Linux Systems Administrator, Site Reliability Engineer, Platform Engineer).
- **Zero Fabrication Guarantee**: Strictly prevents hallucination of companies, dates, degrees, or unverified skills.

### 2. Autonomous Job Discovery Engine
- **Multi-Source Ingestion**: Searches LinkedIn Jobs, Indeed, Naukri, Foundit, Wellfound, Instahyre, Glassdoor, Cutshort, Hirist, and direct career pages.
- **Configurable Apify Actors**: Integrates with Apify actors (`curious_coder/linkedin-jobs-scraper`, `misceres/indeed-scraper`, etc.) with automatic token authentication and data normalization.
- **Deterministic Deduplication**: Generates a unique SHA-256 fingerprint for every job posting (`hash(title + company + location)`) to eliminate duplicate listings across crawlers.

### 3. AI Compatibility Matching Engine
- **0–100 Compatibility Score**: Evaluates technical skills, AWS knowledge, Linux expertise, networking, containerization (Docker/Kubernetes), CI/CD pipelines, and experience duration.
- **Categorization**:
  - `90–100`: Excellent Match
  - `75–89`: Strong Match
  - `60–74`: Potential Match
  - `< 60`: Low Match
- **Transferable Skills Identification**: Automatically maps related technologies (e.g. Prometheus to Datadog; Bash to Python; Jenkins to GitHub Actions).
- **Seniority Safeguard**: Filters out Staff/Principal/Architect roles when profile experience indicates junior/mid levels.

### 4. ATS-Friendly Resume Builder
- **Clean Single-Column Layout**: Strict compliance with ATS scanners (Taleo, Greenhouse, Workday) using standard fonts and linear hierarchy (no complex tables or parse-breaking graphics).
- **Keyword Gap Optimization**: Extracts essential keywords from the job description and sharpens genuine experience bullet points with impact-driven action verbs.
- **Multi-Format Export**: Generates clean PDF and DOCX documents downloadable directly from the dashboard.
- **Tailored Cover Letters**: Synthesizes a customized cover letter for each specific company and opportunity.

### 5. Automated Job Application Engine
- **Two Execution Modes**:
  - **Mode A (Assisted Apply)**: Synthesizes form fields and answers; pauses at the approval gate for explicit 1-click user review before submission.
  - **Mode B (Autonomous Auto Apply)**: Policy-governed auto-submission only when match score exceeds the user's threshold and zero sensitive questions exist.
- **Mandatory Approval Gates**: Halts and requires manual review for sensitive declarations: desired salary commitments, immigration/visa sponsorship, and legal declarations.
- **Compliance Rules**: Never bypasses CAPTCHA, MFA, or security boundaries.

### 6. Recruiter Discovery & Outreach
- **Recruiter Identification**: Extracts publicly listed recruiters, hiring managers, and talent partners associated with job postings.
- **Channel Support**:
  - LinkedIn connection notes (strictly ≤ 300 characters).
  - LinkedIn recruiter InMail/messages.
  - Cold email outreach.
  - Application follow-up emails (scheduled 3–7 days post-apply).
  - Thank-you notes.

### 7. Central Dashboard & Application Pipeline
- **13 Management Views**: Dashboard, My Resume, Job Discovery, Recommended Jobs, ATS Resume Builder, Applications, Recruiter Finder, Email Outreach, LinkedIn Outreach, Follow-ups, Analytics, Integrations, Settings.
- **Pipeline Progression**: Discovered → Analyzed → Shortlisted → Resume Customized → Ready for Approval → Applied → Recruiter Contacted → Interview → Offer / Rejected.

---

## Directory Structure

```
autonomous-job-agent/
├── backend/
│   ├── app/
│   │   ├── main.py                     # FastAPI application setup & lifecycle
│   │   ├── config.py                   # Pydantic Settings
│   │   ├── core/
│   │   │   ├── database.py             # SQLAlchemy Async & Sync engines
│   │   │   ├── security.py             # Password hashing, JWT & AES credential encryption
│   │   │   └── logging.py              # Structured logging
│   │   ├── models/                     # SQLAlchemy Models (15 tables)
│   │   ├── schemas/                    # Pydantic v2 schemas
│   │   ├── services/
│   │   │   ├── resume_parser.py        # PDF/DOCX multi-modal extraction
│   │   │   ├── apify_service.py        # Apify actor integration
│   │   │   ├── job_normalizer.py       # Deduplication & fingerprinting
│   │   │   ├── job_discovery.py        # Multi-source scraper orchestrator
│   │   │   ├── ai_matcher.py           # 0-100 compatibility scoring
│   │   │   ├── ats_optimizer.py        # Keyword extraction & honest rewriting
│   │   │   ├── document_generator.py   # PDF & DOCX generation (ReportLab & docx)
│   │   │   ├── application_runner.py   # Application workflow & approval gate
│   │   │   ├── recruiter_service.py    # Recruiter extraction
│   │   │   ├── outreach_service.py     # Outreach message synthesis
│   │   │   ├── scheduler_service.py    # Autonomous daily cycles
│   │   │   └── llm_provider.py         # Multi-provider LLM interface
│   │   └── api/v1/                     # REST API routers
│   ├── tests/
│   │   └── test_end_to_end_backend.py  # Comprehensive end-to-end test suite
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── app/                        # Next.js 14 App Router (all 13 views)
│   │   ├── components/                 # Navigation, JobCard, Modals
│   │   └── lib/api.ts                  # Typed client library
│   ├── package.json
│   └── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## Quickstart & Local Installation

### Prerequisites
- Python 3.10+
- Node.js 18+ and npm
- (Optional) Docker and Docker Compose

### 1. Backend Setup
```bash
cd backend

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# (Optional) Install Playwright browser
playwright install chromium

# Copy environment file
cp .env.example .env

# Run end-to-end automated verification test
python tests/test_end_to_end_backend.py

# Start backend server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
API Documentation will be accessible at: `http://localhost:8000/docs`

### 2. Frontend Setup
```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```
Dashboard will be accessible at: `http://localhost:3000`

### 3. Docker Compose Deployment (Production)
```bash
docker-compose up --build -d
```
Services deployed:
- PostgreSQL 16 on port `5432`
- Redis 7 on port `6379`
- FastAPI Backend on port `8000`
- Next.js 14 Dashboard on port `3000`

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `ENV` | Environment mode (`development`/`production`) | `development` |
| `DATABASE_URL` | SQLAlchemy async database connection string | `sqlite+aiosqlite:///app.db` |
| `SECRET_KEY` | Secret key for JWT and AES-GCM credential encryption | (Required in production) |
| `LLM_PROVIDER` | AI provider (`openai`, `anthropic`, or fallback) | `openai` |
| `OPENAI_API_KEY` | OpenAI API key for GPT-4o / GPT-4o-mini | Optional |
| `ANTHROPIC_API_KEY` | Anthropic Claude API key | Optional |
| `APIFY_API_TOKEN` | Apify API token for LinkedIn/Indeed actors | Optional |
| `AUTO_APPLY_ENABLED` | Enable autonomous mode B submission | `False` (Assisted mode default) |
| `MIN_MATCH_SCORE_TO_SHORTLIST` | Minimum score to shortlist an opportunity | `70.0` |

---

## Security & Compliance
- **Credential Encryption**: All API keys and tokens entered in the UI are encrypted at rest using AES-GCM/Fernet cryptography.
- **Anti-Spam Controls**: Strict rate limiting and human approval gates on recruiter outreach.
- **No CAPTCHA/MFA Bypass**: Automatically halts application workflows when security challenges are encountered.
