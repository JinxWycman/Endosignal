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
2. **Otherwise the model scores the answers.** A scikit-learn logistic regression uses 13 symptom and history features and returns a probability, banded as **low** (< 0.35), **moderate** (0.35 to 0.60) or **high** (≥ 0.60). The cut-offs are settings
   (`RISK_LOW_MAX`, `RISK_HIGH_MIN`). Patients see the labels "Lower likelihood", "Moderate likelihood",
   "Higher likelihood" and "Urgent"; the API keeps `low | moderate | high | urgent`.
3. **SHAP explains the score.** The top contributing factors are shown to the patient and the clinician.
4. **Each check gets a reference code** (e.g. `ES-7KQ2-M4HD`). The patient can open their result or download a PDF report with it, and clinicians review it in the queue.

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

You need Python 3.11 (3.11.9 is pinned in `backend/.python-version`) and Node.js 20+.
`scikit-learn==1.4.2` and `numpy==1.26.4` have no wheels for the newest Python releases.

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

Open http://localhost:3000. The clinician dashboard is at `/clinician`. Use a personal key from
`python create_clinician.py "Your Name"`, or the shared demo key `demo123` when the backend has `DEMO_MODE=true`.

### 3. Tests

```bash
cd backend
pip install pytest httpx
pytest
```

## Deploying

The backend runs on **Render** and the frontend on **Vercel**. `render.yaml` at the repo root is a
Render Blueprint that creates both the API web service and its Postgres database.

### Backend on Render

1. In Render, choose **New -> Blueprint** and select this repository. Render reads `render.yaml`:
   - web service `endosignal-api`, root `backend`, build `pip install -r requirements.txt`
   - start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`: **one worker only**, because the
     USSD/SMS replay and rate-limit memory is per process
   - health check `/api/health`
   - Postgres database `endosignal-db`, wired to `DATABASE_URL`
2. Python is pinned by `backend/.python-version` (`3.11.9`). If Render ignores it, set the env var
   `PYTHON_VERSION=3.11.9` on the service instead.
3. Fill in the variables marked `sync: false` when Render asks:

| Variable | Value |
|---|---|
| `CLINICIAN_KEY` | a long random secret (not `demo123`); only used when `DEMO_MODE=true` |
| `DEMO_MODE` | `false` for real use: clinicians then need personal keys (`python create_clinician.py` in the Render shell) |
| `FRONTEND_URL` | your Vercel URL, e.g. `https://endosignal.vercel.app` (CORS) |
| `USSD_ENABLED`, `SMS_ENABLED` | `true` to mount the channel routers |
| `AT_USERNAME` | `sandbox` (any other value is refused) |
| `AT_API_KEY` | your Africa's Talking **sandbox** API key |
| `AT_SHORTCODE` | your sandbox SMS shortcode |
| `USSD_SERVICE_CODE` | e.g. `*384*1234#` |

Notes:

- **Use Render Postgres, not SQLite.** Render's disk is wiped on every deploy and restart, so a
  SQLite file loses every assessment. Render's `postgres://` / `postgresql://` URLs are rewritten
  to `postgresql+psycopg://` automatically (only psycopg v3 is installed).
- **Free-tier sleep.** A free Render instance sleeps after about 15 minutes without traffic and
  takes longer to wake than Africa's Talking waits for a USSD reply (about 20 s), so the first
  dial fails. Use a paid instance, or open `https://<service>.onrender.com/api/health` a minute
  before a demo.
- `model.joblib` is committed, so the service does not train at build time.

### Frontend on Vercel

1. Import the repo in Vercel and set the **root directory** to `frontend`.
2. Set `NEXT_PUBLIC_API_URL=https://<service>.onrender.com` (no trailing slash). Leave
   `NEXT_PUBLIC_USE_MOCKS` unset or `false`.
3. After the first deploy, put the Vercel URL in the backend's `FRONTEND_URL` and redeploy the
   backend, or the browser will block API calls (CORS).

### Africa's Talking callbacks

In the Africa's Talking **sandbox** dashboard, point the callbacks at the Render URL (no ngrok needed):

| Where in the sandbox | URL |
|---|---|
| USSD -> service code callback | `https://<service>.onrender.com/api/channels/ussd` |
| SMS -> SMS Callback URLs -> Incoming Messages | `https://<service>.onrender.com/api/channels/sms/incoming` |
| SMS -> SMS Callback URLs -> Delivery Reports | `https://<service>.onrender.com/api/channels/sms/delivery` |

Leave `CHANNELS_WEBHOOK_SECRET` **unset**: Africa's Talking cannot send the `X-Webhook-Secret`
header, so setting it makes every callback fail with 401.

This deployment is still **sandbox only**. Use the Africa's Talking simulator to test; real phones
are not reached, and going live needs a production account and Data Protection Act registration.

## Documentation

- [Backend README](backend/README.md): endpoint reference, model details, environment variables
- [Frontend README](frontend/README.md): frontend setup and environment
- [USSD and SMS channels](backend/app/channels/README_channels.md): Africa's Talking sandbox setup

## Team

Built as a hackathon project (Track 1: AI/ML for Diagnostics and Decision Support) by the backend, frontend, ML and USSD/SMS teams.

## Disclaimer

ENDOSIGNAL gives decision support, not a diagnosis. Its model is trained on simulated data and has not been clinically validated. Anyone with urgent symptoms should seek medical care immediately.
