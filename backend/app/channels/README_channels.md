# ENDOSIGNAL USSD and SMS channels

Africa's Talking **sandbox and simulator only**. `send_sms` refuses any `AT_USERNAME` other than `sandbox`.

```
Dial code -> USSD: register / login / menu
          -> SMS: 4 red-flag questions, then 13 model questions
          -> run_assessment(db, "ussd", answers, red_flags, phone)
          -> SMS with next step and ref code; result shows in the clinician queue
```

## Dependencies

All in `backend/requirements.txt` (`pytest httpx` for tests). Python 3.11.9 is pinned in
`backend/.python-version`.

## Environment variables

| Name | Needed | Meaning |
|---|---|---|
| `AT_USERNAME` | yes | `sandbox` |
| `AT_API_KEY` | yes | sandbox API key. Without it SMS are skipped and a warning is logged |
| `AT_SHORTCODE` | yes | your sandbox SMS shortcode (the sender) |
| `USSD_SERVICE_CODE` | no | e.g. `*384*1234#`. If set, other codes are rejected and SMS texts show it instead of `*XXX#` |
| `CHANNELS_WEBHOOK_SECRET` | no | **leave unset with Africa's Talking**: it cannot add the `X-Webhook-Secret` header, so every callback would get 401 |

The code reads real environment variables, not a `.env` file. Never commit the API key.

## Africa's Talking sandbox setup

1. Sign in at https://account.africastalking.com and open the **Sandbox** app.
2. **API key:** Settings -> API Key -> generate and copy it.
3. **USSD code:** USSD -> Service Codes -> create a channel. Note the code, e.g. `*384*1234#`.
4. **SMS shortcode:** SMS -> Short Codes -> create one.

## Run

The channels run inside the main backend (`app.main`); there is no separate dev server.
The usual setup is the Render deployment (see "Deploying" in the root README): set the variables
above on the Render service, plus `USSD_ENABLED=true` and `SMS_ENABLED=true`.

To run locally (PowerShell):

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:USSD_ENABLED = "true"
$env:SMS_ENABLED = "true"
$env:AT_USERNAME = "sandbox"
$env:AT_API_KEY = "<your sandbox key>"
$env:AT_SHORTCODE = "<your shortcode>"
$env:USSD_SERVICE_CODE = "<your ussd code>"
uvicorn app.main:app --port 8000
```

Africa's Talking can only call a public https address, so a local server needs a tunnel; the
deployed Render URL avoids that.

## Callback URLs

| Where in the sandbox | URL |
|---|---|
| USSD service code callback | `https://<service>.onrender.com/api/channels/ussd` |
| SMS -> SMS Callback URLs -> Incoming Messages | `https://<service>.onrender.com/api/channels/sms/incoming` |
| SMS -> SMS Callback URLs -> Delivery Reports | `https://<service>.onrender.com/api/channels/sms/delivery` |

## Try it in the simulator

1. Open https://developers.africastalking.com/simulator and enter `+254711000000`.
2. In **USSD**, dial your code. Choose `1` to register, pick a language, set and confirm a PIN, agree.
3. In **SMS**, the first question arrives. Reply to your shortcode with the number shown.
4. Answer `2` to the first four questions to see the full flow, or `1` to see the urgent exit.

SMS commands: `START`, `STOP`, `STATUS` (or `RESULT`), `HELP`.

## For the web team

`POST /api/channels/sms/send` with JSON `{"ref_code": "ES-7KQ2-M4HD", "phone": "0711000000"}`
returns `{"status": "queued"}` (accepted, not confirmed delivered), or 422 `{"detail": "..."}`.

## Tests

```powershell
cd backend
python -m pytest app/channels/tests -q
```

They use a temporary database, a fake assessment and capture SMS instead of sending them.

## Merge checklist

- [x] Backend provides `app.db` (`get_db`, `SessionLocal`, `engine`, `Base`), `app.questions.QUESTIONS`
      and `app.services.assessment.run_assessment(db, channel, answers, red_flags, phone)`.
- [x] `run_assessment` is a normal (not `async`) function and **accepts empty `answers` when a red
      flag is true** (urgent early exit).
- [x] Delete `_stubs.py`, `dev_server.py` and `_dev.db` (and the `try/except ImportError` fallbacks).
- [x] `main.py` mounts `ussd.router` at `/api/channels/ussd` and `sms.router` at `/api/channels/sms`.
      The channel tables are created on first use.
- [x] Set `USSD_ENABLED=true` and `SMS_ENABLED=true`.
- [x] Start the backend and check there is no "using _stubs" or "FAKE" warning in the log
      (the stubs are gone, so these warnings can no longer appear).
- [ ] Complete a check started by USSD and confirm it appears in the clinician queue.

## Known limits

- Replay, duplicate and rate-limit memory is per process: run one backend worker.
- 5 wrong PINs lock a phone for 30 minutes (table `endo_pin_attempts`, survives restarts).
  The same lockout applies to the web "delete this check" PIN.
- `/sms/send` returns 404 for an unknown ref code and is rate-limited (5/min per IP, 3/hour per phone).
- USSD menu option 3, "Delete my data", removes the registration, PIN, SMS sessions and the
  phone number on past checks; the checks themselves stay, anonymised, for statistics.
- The invalid-reply count is per symptom check: the third bad reply cancels it.
- Kiswahili wording needs review by a fluent speaker, ideally a clinician.
- Question wording comes only from `app/questions.py` (`sms_en` / `sms_sw`: the web wording in
  plain ASCII). `flows.py` holds only the SMS order. `tests/test_wording.py` checks the SMS and
  web texts match and that every SMS fits in 160 characters.
