# ENDOSIGNAL

**Explainable AI decision support to help clinicians recognise possible endometriosis earlier.**

Endometriosis often takes years to diagnose. ENDOSIGNAL lets a patient answer a short symptom check on the web or by USSD. It returns a risk level with the factors that drove it, and sends the case to a clinician triage queue. It supports a clinician's judgement and does not replace it.

> ⚠️ All training data is **simulated**. ENDOSIGNAL is a hackathon prototype, not a medical device, and must not be used for diagnosis.

## How it works

```
Patient web form (Next.js) ─┐
                            ├─► FastAPI ─► Postgres / SQLite
USSD (Africa's Talking) ────┘     │  (logistic regression + urgent-care rules)
                                  └─► SMS with a reference code
Clinician dashboard (Next.js) ◄── FastAPI
```

1. **Red-flag rules run first.** Four urgent symptoms (sudden severe pain, pain with a missed period, fever with pelvic pain, heavy bleeding with dizziness) mark the check **urgent** and skip the model.
2. **Otherwise the model scores the answers.** A scikit-learn logistic regression uses 13 symptom and history features and returns a probability, banded as **low** (< 0.35), **moderate** (0.35 to 0.60) or **high** (≥ 0.60).
3. **SHAP explains the score.** The top contributing factors are shown to the patient and the clinician.
4. **Each check gets a reference code** (e.g. `ES-7KQ2`). The patient can open their result or download a PDF report with it, and clinicians review it in the queue.

## Features

- **Patient symptom check** in English and Kiswahili, with no name required
- **Quick Exit button** that leaves the site instantly, for patients who need privacy
- **Explainable results**: risk level, top factors chart and a downloadable PDF report
- **Clinician dashboard**: triage queue filtered by status, case detail and status updates, protected by a clinician key
- **USSD and SMS channel** through the Africa's Talking sandbox, for phones without internet
- **Safe by default**: if no model is loaded, non-urgent checks return an error instead of a made-up score, and phone numbers are never returned or logged

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS 4 |
| Backend | Python, FastAPI, SQLAlchemy 2, Pydantic v2 |
| ML | scikit-learn (StandardScaler + LogisticRegression), SHAP |
| Reports | ReportLab (PDF) |
| Database | PostgreSQL, with a SQLite fallback |
| Channels | Africa's Talking USSD and SMS (sandbox) |

## Project structure

```
Endosignal/
├── backend/                 FastAPI API, model training, tests
│   ├── app/
│   │   ├── routers/         public and clinician endpoints
│   │   ├── services/        assessment, ML, red-flag rules, PDF report, ref codes
│   │   └── channels/        USSD and SMS (Africa's Talking)
│   ├── data/                simulated training dataset (10,000 rows)
│   ├── train.py             trains and saves model.joblib
│   └── seed.py              inserts demo assessments
└── frontend/                Next.js patient and clinician app
    ├── app/                 pages: home, check, result, clinician
    ├── components/
    └── lib/                 API client, questions, translations, mocks
```

## Getting started

You need Python 3.11+ and Node.js 20+.

### 1. Backend (port 8000)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # leave DATABASE_URL empty to use SQLite

python train.py                  # train the model (prints CV ROC AUC and accuracy)
python seed.py                   # optional: add 12 demo assessments
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 2. Frontend (port 3000)

```bash
cd frontend
npm install
cp .env.example .env.local       # set NEXT_PUBLIC_USE_MOCKS=true to run without the backend
npm run dev
```

Open http://localhost:3000. The clinician dashboard is at `/clinician` (demo key: `demo123`).

### 3. Tests

```bash
cd backend
pip install pytest httpx
pytest
```

## Documentation

- [Backend README](backend/README.md): endpoint reference, model details, environment variables
- [Frontend README](frontend/README.md): frontend setup and environment
- [USSD and SMS channels](backend/app/channels/README_channels.md): Africa's Talking sandbox setup

## Team

Built as a hackathon project (Track 1: AI/ML for Diagnostics and Decision Support) by the backend, frontend, ML and USSD/SMS teams.

## Disclaimer

ENDOSIGNAL gives decision support, not a diagnosis. Its model is trained on simulated data and has not been clinically validated. Anyone with urgent symptoms should seek medical care immediately.
