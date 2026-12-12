# ENDOSIGNAL: master prompt for the improvement phases

You are working in the ENDOSIGNAL repository. It is a hackathon prototype for explainable endometriosis decision support. Patients do a symptom check on the web or by USSD/SMS (Africa's Talking sandbox). Red-flag rules run first, then a logistic regression model scores the answers and SHAP explains the score. A reference code links the patient's result to a clinician triage queue.

Work **one phase at a time**. At the end of each phase, stop and report:
- what changed
- test results
- anything you skipped and why

Do not start the next phase until I say so. Do not commit or push unless I ask.

---

## What already exists (do not rebuild it)

| Area | Where | Notes |
|---|---|---|
| Single scoring entry point | `backend/app/services/assessment.py` → `run_assessment(db, channel, answers, red_flags, phone)` | Web and USSD both call it. Keep it that way. |
| Model training | `backend/train.py` → `backend/model.joblib` (`{"pipeline", "features", "background"}`) | StandardScaler + LogisticRegression, 13 features, `bmi` dropped on purpose, `random_state=42`, 5-fold stratified CV (ROC AUC ≈ 0.847) |
| Inference + SHAP | `backend/app/services/ml.py` | Falls back to coefficient × value if `shap` is missing |
| Red flags | `backend/app/services/rules.py` | 4 flags; when any is true, `level="urgent"`, `probability=null`, the model is skipped |
| Thresholds | `assessment.level_for()` | low < 0.35 ≤ moderate < 0.60 ≤ high |
| Questions | `backend/app/questions.py` | English and Kiswahili |
| PDF report | `backend/app/services/report.py`, `GET /api/assessments/{ref}/report.pdf` | **Already built.** Only extend it. |
| SMS a reference code | `POST /api/channels/sms/send`, wired in `frontend/lib/api.ts` | Already built |
| Web Kiswahili | `frontend/lib/i18n.ts`, `LanguageToggle` | Already built |
| Clinician queue | `backend/app/routers/clinician.py`, statuses `new / reviewed / referred` | One shared `X-Clinician-Key` |
| USSD/SMS channel | `backend/app/channels/` | Reads **real env vars** (`AT_USERNAME`, `AT_API_KEY`, `AT_SHORTCODE`, `USSD_SERVICE_CODE`), not `.env`. Sandbox only: refuses any `AT_USERNAME` other than `sandbox`. |
| Frontend | Next.js 16, React 19, Tailwind 4, `frontend/lib/mocks.ts` for a backend-free demo | API base URL is `NEXT_PUBLIC_API_URL` |

## Rules for every phase

1. **Safety first.**
   - Never invent a risk score. Keep the "no model → error" behaviour.
   - Red flags always override the model.
   - The patient-facing advice must always say it is not a diagnosis.
2. **Privacy.**
   - Phone numbers are never returned by an API and never logged in full (use `mask_phone`).
   - Never log USSD `text`, because it contains PINs.
   - Any new personal or health data needs a stated purpose and consent.
3. **No fabricated real-world data.** Do not list real doctors, clinics, prices, insurance rules or phone numbers you have not been given. Seed data must be clearly marked `DEMO` (`is_demo=true`) and shown with a "demo listing" label in the UI.
4. **Africa's Talking stays sandbox-only.** Do not remove the `AT_USERNAME == "sandbox"` guard.
5. **API contract.** If you change a response shape or an enum, update the backend schemas, the frontend types (`frontend/lib/types.ts`), the mocks (`frontend/lib/mocks.ts`) and the tests in the same phase. Prefer adding fields to renaming them.
6. **Tests.** Every phase ends green:
   - `cd backend && pytest` (includes `app/channels/tests`)
   - `cd frontend && npm run lint && npm run build`

   Add tests for every new endpoint and rule.
7. **Database changes.** There is no migration tool. New tables are fine because `create_all` makes them. To add columns to existing tables, write a small idempotent migration helper that runs at startup (`ALTER TABLE ... ADD COLUMN` if missing), and test it on SQLite and on Postgres-style SQL.
8. **Secrets.** Never commit `.env`. Add every new setting to `backend/.env.example` (or `frontend/.env.example`) and to the README tables.
9. **Scope.** Do only what the phase asks. Put ideas for later under "Follow-ups" in your phase report.

---

## Phase 0: Deploy readiness and clean-up (Render + Vercel)

Goal: the backend runs on Render, the frontend on Vercel, and USSD works against the Render URL with no ngrok.

1. **Pin Python.** `scikit-learn==1.4.2` and `numpy==1.26.4` have no wheels for very new Python versions, and Render's default Python may be newer than they support. Add `backend/.python-version` containing `3.11.9` (Render reads this file), and document `PYTHON_VERSION=3.11.9` as the alternative.
2. **Fix Postgres URLs.** Render gives `postgres://...` or `postgresql://...`. SQLAlchemy then looks for `psycopg2`, but only `psycopg` (v3) is installed. In `app/config.py`'s `DATABASE_URL` validator, rewrite `postgres://` and `postgresql://` to `postgresql+psycopg://`. Add a unit test.
3. **Check the model loads with the pinned versions.** In a clean venv from `requirements.txt`:
   - Load `model.joblib`, run one prediction, and confirm `ml._explainer is not None` (real SHAP, not the fallback).
   - If loading warns about a version mismatch, run `python train.py` again and report the new metrics.
4. **Remove the channel dev scaffolding** from the merge checklist in `backend/app/channels/README_channels.md`: delete `_stubs.py` and `dev_server.py`, plus the `try/except ImportError` fallbacks that import `_stubs`. Make sure the channel tests still pass without them. Tick the checklist.
5. **Add `render.yaml`** (Blueprint):
   - web service, root `backend`
   - build: `pip install -r requirements.txt`
   - start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` (a single worker: the channel's replay and rate-limit memory is per process)
   - health check path `/api/health`
   - env vars listed with `sync: false` for secrets: `DATABASE_URL`, `CLINICIAN_KEY`, `FRONTEND_URL`, `USSD_ENABLED`, `SMS_ENABLED`, `AT_USERNAME`, `AT_API_KEY`, `AT_SHORTCODE`, `USSD_SERVICE_CODE`
   - a Render Postgres database
6. **Write a "Deploying" section in the root README** covering:
   - Render Postgres (SQLite on Render is wiped on every redeploy)
   - free-tier sleep: USSD times out after about 20 s, so either use a paid instance or call `/api/health` just before a demo
   - Vercel with `NEXT_PUBLIC_API_URL=https://<service>.onrender.com`
   - setting `FRONTEND_URL` on the backend for CORS
   - the three Africa's Talking callback URLs: `https://<service>.onrender.com/api/channels/ussd`, `/api/channels/sms/incoming` and `/api/channels/sms/delivery`
   - leaving `CHANNELS_WEBHOOK_SECRET` unset, because Africa's Talking cannot send that header
   - a reminder that this is still sandbox
7. **Do not** change any features in this phase.

**Done when:** tests pass, the URL rewrite is tested, the stubs are gone, `render.yaml` and the README section exist, and you have reported which Python and scikit-learn versions the model was verified with.

---

## Phase 1: Security and privacy corrections

1. **Reference codes that can't be guessed.**
   - Today a code is `ES-` plus 4 characters from a 32-character alphabet (about 1M codes). `GET /api/assessments/{ref}` and `/report.pdf` need no login, so the codes can be enumerated.
   - Move to `ES-` plus **8** characters from the same alphabet. Keep accepting the old 4-character format for existing rows.
   - Update every place that validates the pattern. Search for `ES-` and `REF_PATTERN`; this includes `app/channels/sms.py`, the frontend, the mocks and the tests.
   - The code must still be easy to read out over the phone in an SMS. Display it as `ES-XXXX-XXXX` but accept it with or without the dash.
2. **Rate limiting** with an in-memory, per-process limiter (we run one worker; document that) on:
   - `GET /api/assessments/{ref}` and `/report.pdf`, per IP, e.g. 30 per minute, returning 429 `{"detail": ...}`
   - `POST /api/assessments`
   - `POST /api/channels/sms/send`: per IP and per phone, and also check that the reference code exists before queuing
3. **USSD PIN lockout.** After 5 wrong PINs, lock that phone for 30 minutes. Store this in the channel tables so it survives restarts, and tell the user the lock is temporary. Never log PINs.
4. **Individual clinician accounts, keeping the current header contract.**
   - New table `clinicians` with: id, name, facility (nullable), a hash of their personal key (PBKDF2, as in `channels/security.py`), active, created_at.
   - The frontend still sends `X-Clinician-Key`; the backend finds which clinician owns that key.
   - Add a small CLI script `backend/create_clinician.py` that prints a new key once.
   - Keep `CLINICIAN_KEY` from `.env` working only when `DEMO_MODE=true` (new setting, default `false` in `.env.example`; document it).
5. **Audit log.** New table `audit_events` with: clinician_id, action (`view_queue`, `view_case`, `update_status`, ...), ref_code, timestamp. Record events in the clinician routes. No answers or phone numbers in this table.
6. **Patient data rights.**
   - Add `DELETE /api/assessments/{ref}`, which requires the reference code plus the USSD PIN or a confirmation step, to remove one check.
   - Add a USSD menu option "Delete my data" (requires the PIN) that removes the patient row, their sessions, and the phone number stored on their assessments. Keep the assessments themselves, anonymised, for statistics, and say so in the consent text.
7. **Consent text.** Review the web and USSD consent screens so they state what is stored, why, for how long, and how to delete it. The texts live in `frontend/lib/i18n.ts` and `app/channels/ussd_menu.py`. Flag the Kiswahili texts as "needs review by a fluent clinician" in a comment and in the report.

**Done when:** enumeration and brute-force tests show 429s, lockout is tested, clinician actions show up in the audit log, the delete paths are tested, and the frontend still works with the mocks and against the real API.

---

## Phase 2: Consistent questions and safer result messages

1. **One source of truth for question wording.**
   - Today the web and SMS wordings differ: family history is "*endometriosis*" on the web but "*endometriosis or severe period pain*" by SMS, and pain during sex is "*during or after*" on the web but "*during*" by SMS.
   - Add `sms_en` and `sms_sw` short texts to each entry in `app/questions.py` that **mean exactly the same thing** as the web text. Make `channels/flows.py` read only those. Remove the duplicate texts in `flows.py`.
   - Add a test that every SMS question fits in 160 ASCII characters including its suffix.
2. **Wording of the result levels (display only).**
   - Keep the API enum values `low | moderate | high | urgent`.
   - Change the patient-facing **labels** to "Lower likelihood", "Moderate likelihood", "Higher likelihood" and "Urgent".
   - Rewrite the "low" advice so it never sounds like an all-clear, e.g. "Your answers match fewer of the common signs. Pain that affects your life is not normal: please see a clinician." Update this in the web, SMS and PDF texts, in English and Kiswahili.
3. **Explanations patients can understand.**
   - Patients see the factor names and a plain-language strength, "raised your result a lot / somewhat", using cut-offs you document. They do not see log-odds numbers.
   - Clinicians still see the numbers.
4. **Make thresholds configurable.** Read `RISK_LOW_MAX=0.35` and `RISK_HIGH_MIN=0.60` from settings, keeping the current defaults. **Do not change the defaults here.** Phase 5 decides that with evidence.
5. **Extend the PDF report.** Add the new labels, a "Where to get checked" section (filled in from Phase 3; leave a placeholder now), and the existing disclaimer.

**Done when:** a test checks that web and SMS wording match, the labels are updated in every channel and language, and the thresholds come from config.

---

## Phase 3: Facility finder and referrals to gynaecologists

### 3a. Facility directory
1. New table `facilities` with:
   - id, name, county, sub_county, level (e.g. 2–6), latitude, longitude
   - `services` (JSON list, e.g. `["gynaecology", "ultrasound", "emergency"]`)
   - phone (nullable), `accepts_referrals` (bool), `is_partner` (bool, has agreed to take ENDOSIGNAL referrals)
   - `is_demo` (bool), `source` (text), `updated_at`
2. Add an **import script** `backend/import_facilities.py` that loads a CSV. Document in the README that the intended source is the Kenya Master Health Facility List (KMHFL) export, and that the team must download and check the file. **Do not scrape or call external APIs from the app.**
3. Add a seed file with about 6 facilities marked `is_demo=true` and given obviously fictional names ("Demo County Hospital A"). Never seed real doctor names.
4. Endpoints:
   - `GET /api/facilities?lat=&lng=&service=&limit=5`: nearest first, haversine distance in km
   - `GET /api/facilities?county=&service=`: for channels without GPS
   - `GET /api/counties`: list of the 47 counties
5. **Web:** on the result page, a "Find a facility near me" button that uses browser geolocation (asks for permission and does not store the location), with a county picker as fallback. For urgent results, show facilities with `emergency` services first and the line "Go today".
6. **USSD/SMS:**
   - Add a menu option "Find a facility". The user picks a county (paginated list, about 8 counties per screen, with "Next" and "Back").
   - Reply by SMS with up to 3 facilities: name, sub-county, phone if known.
   - When an SMS check ends as **urgent**, immediately ask for the county (or use a stored one) and send emergency-capable facilities.
7. **County on the assessment.** Add an optional `county` field to assessments (not a model feature) for facility suggestions and Phase 6 analytics.
8. **PDF report.** Fill the "Where to get checked" section with up to 3 facilities when a county or location was given.

### 3b. Referral workflow
1. **"Request a referral"** on the result page (and as a USSD menu option):
   - The patient picks a **partner** facility.
   - They tick an explicit consent box: "I agree to share my answers and result (not my phone number unless I tick the next box) with this facility."
   - A second, optional box agrees to share the phone number so the clinic can call.
   - Store a `referrals` row with: ref_code, facility_id, consent_text_version, consent_at, share_phone (bool), status.
2. **Clinicians linked to a facility** see referrals to their facility in the queue.
3. **Extend the statuses** to `new → reviewed → referred → seen → closed`. Status changes are written to the audit log.
4. **Notify the patient** by SMS when the referral is accepted or seen (sandbox), only if they shared a phone number or came through USSD.
5. **No referrals to facilities with `is_partner=false`.** The directory is for information; referrals go only to partners who agreed.

**Done when:** the facility search works by location and by county, the urgent path suggests facilities on both web and USSD, the referral consent is stored and tested, and the queue filters by facility.

---

## Phase 4: Follow-up and outcome recording (the real-data pipeline)

This is the most important phase scientifically. It turns the system from a demo on simulated data into a way to collect real labelled data.

1. **Recording outcomes (clinician).** New table `outcomes` with:
   - ref_code, clinician_id, recorded_at
   - `diagnosis`: `endometriosis_confirmed | endometriosis_suspected | other_diagnosis | no_finding | not_seen | unknown`
   - `method`: `laparoscopy | histology | ultrasound | mri | clinical_assessment | other`
   - `other_diagnosis_text` (nullable, short), notes (short, no names)
   - A case-detail form in the clinician UI. Only a confirmed diagnosis with method `laparoscopy` or `histology` counts as a **gold-standard label**. Store that as a derived flag.
2. **Patient follow-up by SMS** (sandbox), only if the patient agreed at the end of the check ("Can we SMS you in 4 weeks to ask if you saw a clinician?"):
   - New table `followups` with: ref_code, due_at, sent_at, response, status.
   - The message is "Did you see a clinician about your symptoms? 1. Yes 2. Not yet 3. Could not afford/reach one". Patient replies are handled by the existing inbound SMS webhook.
   - Add `POST /api/admin/run-followups`, protected by a new `ADMIN_KEY` setting, which sends due follow-ups. Document running it from a **Render Cron Job**. No background scheduler inside the web process.
3. **Export for research.** Add `backend/export_outcomes.py`, which writes a de-identified CSV: the 13 features, red flags, level, probability, model version, channel, county, outcome, method, gold-standard flag. No phone numbers, reference codes or free-text notes.
4. **Model versioning.** Store `model_version` (hash of `model.joblib` plus the training date) on every new assessment, so we always know which model produced which score.

**Done when:** outcomes can be recorded and exported, follow-ups send and replies are stored, model_version is saved, and all of it is tested.

---

## Phase 5: ML evaluation and model card

Do **not** change the production model or thresholds in this phase. Produce the evidence; the team decides.

1. **`backend/evaluate.py`**, which writes `backend/reports/evaluation.md` plus PNG charts:
   - 5-fold CV ROC AUC, PR AUC, Brier score
   - **Calibration curve**: reliability diagram plus expected calibration error
   - **Threshold table**: sensitivity, specificity, PPV and NPV at the current thresholds, and at the thresholds that give 85%, 90% and 95% sensitivity
   - **Decision curve analysis**: net benefit compared with treat-all and treat-none
   - **Subgroups**: performance by age band (18–24, 25–34, 35–49) and, once real data exists, by channel and county
   - **Collinearity**: correlation matrix and VIF. Explain why `days_missed_per_month` gets a coefficient of about 0.
   - **Baseline comparison**: a gradient-boosted tree with the same CV, reported only for comparison
   - Everything uses `random_state=42` so the results can be reproduced.
2. **`backend/MODEL_CARD.md`**:
   - intended use (decision support, not diagnosis)
   - training data (simulated, 10,000 rows, why BMI was dropped)
   - metrics, limitations, known gaps (age 18–49 only, no real-patient validation)
   - fairness checks to do
   - version history
3. **Threshold recommendation.** In the report, recommend thresholds that reach at least 90% sensitivity for "moderate or above", and show the cost (more false positives). **Leave the config defaults unchanged.** I will decide.
4. **Make sure SHAP really runs in production.** Log at startup which explainer is active, and expose it in `/api/health` (e.g. `"explainer": "shap" | "coefficient"`).
5. **Retraining on real data (prepared, not run).** Document in the model card how `train.py` should be pointed at the Phase 4 export once there are enough gold-standard outcomes. The model must never be trained on simulated and real data mixed without the mix being clearly reported.

**Done when:** `python evaluate.py` runs from a clean checkout, the report and model card exist, and `/api/health` shows the explainer.

---

## Phase 6 (optional): Symptom diary and analytics

Only start this if I confirm.

1. **Cycle diary.**
   - Patients who agree get a monthly SMS: "Pain this cycle 0–10? Days missed?"
   - Web users can log the same with their reference code plus a 4-digit PIN set at the end of the check.
   - Table `diary_entries`. Show a small trend chart on the clinician case page and in the PDF.
2. **Clinician and admin analytics page:**
   - checks per week
   - risk-level distribution
   - checks by county
   - median time from `new` to `reviewed`
   - referral counts
   - outcome counts

   Totals only; no single patient can be identified. Hide any count below 5.
3. **Offline support (PWA)** for the web check, if it fits in the time available.

---

## Out of scope for these phases (list as follow-ups, do not build)

- A WhatsApp channel (needs a WhatsApp Business provider and its approval process)
- Peer-support or anonymous Q&A forums (need human moderation and a safeguarding plan)
- Insurance or SHA coverage information (needs facts checked by a person; do not write prices or coverage rules)
- KHIS/DHIS2 reporting and FHIR/KenyaEMR integration (needs Ministry of Health or partner agreements)
- An adolescent (under-18) version (needs ethics approval and guardian-consent design)
- The WERF EPHect questionnaire or EHP-5 (needs a clinical review of how they fit the 13-feature model)
- Going live on Africa's Talking (production account, billing, Data Protection Act / ODPC registration)

## How to report at the end of each phase

1. A summary of the changes (files touched, new tables and endpoints, new env vars)
2. Test output: `pytest` and the frontend `lint` / `build`
3. Manual checks you ran: curl commands, the AT simulator steps if a channel changed
4. Anything skipped or needing a human decision
5. Follow-ups
