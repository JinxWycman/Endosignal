# ENDOSIGNAL Backend

Explainable AI decision support for endometriosis recognition.

## Stack
Python 3.11 · FastAPI · SQLAlchemy 2 · Pydantic v2 · scikit-learn · SHAP · ReportLab · Postgres (SQLite fallback)

## Setup

```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env
# Edit .env with your DATABASE_URL and CLINICIAN_KEY
```

## Model

```bash
python train.py
```

Trains `Pipeline(StandardScaler, LogisticRegression)` on `data/endosignal_simulated_10000.csv`
(bmi is dropped), prints 5-fold CV ROC AUC / accuracy and a held-out report, and saves
`model.joblib` = `{"pipeline", "features", "background"}`. The background sample is the
SHAP baseline for the top-factor explanations.

If `model.joblib` is missing, the ML team's `endosignal_lr.joblib` (a bare pipeline) is used instead.
If neither exists the app still starts, but `POST /api/assessments` returns 503 for non-urgent
checks: it never invents a score. Red-flag (urgent) checks always work because they skip the model.

## Seed demo data

```bash
python seed.py
```

Inserts 12 demo assessments (mix of low/moderate/high/urgent, web and ussd channels).

## Run the server

```bash
uvicorn app.main:app --reload --port 8000
```

Swagger UI: http://localhost:8000/docs

## Tests

```bash
pip install pytest httpx
pytest
```

---

## Endpoint Reference

### Health & Config

```bash
curl http://localhost:8000/api/health
# {"status":"ok"}

curl http://localhost:8000/api/config
# {"sms_enabled":false,"ussd_enabled":false}
```

### Questions

```bash
curl http://localhost:8000/api/questions
```

### Submit Assessment

```bash
curl -X POST http://localhost:8000/api/assessments \
  -H "Content-Type: application/json" \
  -d '{
    "channel": "web",
    "answers": {
      "age": 28,
      "chronic_pain_level": 8.5,
      "irregular_periods": 1,
      "infertility": 1,
      "hormone_abnormality": 1,
      "disabling_period_pain": 1,
      "pelvic_pain_between_periods": 1,
      "heavy_bleeding": 1,
      "pain_during_sex": 1,
      "pain_passing_urine_or_stool": 1,
      "bloating_or_nausea": 1,
      "family_history": 1,
      "days_missed_per_month": 5
    },
    "red_flags": {
      "sudden_severe_pain": false,
      "missed_period_with_pain": false,
      "fever_with_pelvic_pain": false,
      "heavy_bleeding_with_dizziness": false
    }
  }'
```

### Get Assessment by Ref Code

```bash
curl http://localhost:8000/api/assessments/ES-7KQ2
```

### Download PDF Report

```bash
curl http://localhost:8000/api/assessments/ES-7KQ2/report.pdf --output report.pdf
```

### Clinician Queue

```bash
curl http://localhost:8000/api/clinician/queue \
  -H "X-Clinician-Key: demo123"

# Filter by status
curl "http://localhost:8000/api/clinician/queue?status=new&limit=20" \
  -H "X-Clinician-Key: demo123"
```

### Update Assessment Status

```bash
curl -X PATCH http://localhost:8000/api/clinician/assessments/ES-7KQ2 \
  -H "Content-Type: application/json" \
  -H "X-Clinician-Key: demo123" \
  -d '{"status": "reviewed"}'
```

---

## For the USSD/SMS Developer

Place your files in `backend/app/channels/`:

- `app/channels/ussd.py` – USSD handler
- `app/channels/sms.py` – SMS handler

Each file must expose a `router = APIRouter()`.

Your routes will be mounted at:
- `/api/channels/ussd` (if `USSD_ENABLED=true` in `.env`)
- `/api/channels/sms` (if `SMS_ENABLED=true` in `.env`)

### Calling the assessment engine

```python
from app.services.assessment import run_assessment
from app.db import get_db

# Inside your route handler:
result = run_assessment(
    db=db,
    channel="ussd",
    answers={...},   # dict with all 13 model fields
    red_flags={...}, # dict with 4 boolean red-flag fields
    phone="+254...", # optional, stored but NEVER returned by API or logged
)
# result is an AssessmentResult schema object
```

### Reusing questions

```python
from app.questions import QUESTIONS
# QUESTIONS is a list of dicts with keys: key, text_en, text_sw, type, min, max, section
```

### Database session

```python
from app.db import get_db
# Use as a FastAPI dependency: db: Session = Depends(get_db)
```

### Important rules
- Do NOT register routes outside `/api/channels/*`
- Do NOT log or return phone numbers
- Do NOT edit files outside `app/channels/`
- Set `USSD_ENABLED=true` or `SMS_ENABLED=true` in `.env` to activate your router

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | SQLite file `backend/endosignal.db` | Postgres or SQLite URL. Empty also means SQLite. `postgres://` and `postgresql://` are rewritten to `postgresql+psycopg://` |
| `CLINICIAN_KEY` | `demo123` | Secret key for clinician endpoints |
| `SMS_ENABLED` | `false` | Enable SMS channel router |
| `USSD_ENABLED` | `false` | Enable USSD channel router |
| `FRONTEND_URL` | empty | Deployed frontend URL, added to the CORS allow-list |
| `PYTHON_VERSION` | (Render only) | Alternative to `backend/.python-version`: set `3.11.9` on Render if the file is not picked up |

## Notes
- If `DATABASE_URL` is empty, falls back to SQLite automatically.
- The app always starts. With no model file, non-urgent checks return 503 (see [Model](#model)).
- All data is simulated. This is not a medical device.
