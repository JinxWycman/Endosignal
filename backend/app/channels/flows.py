"""The 17-question SMS flow and every SMS text.

Keep texts plain ASCII: other characters shrink an SMS from 160 to 70 characters.
"""

import re
from typing import Any, Optional, Union

from app.questions import QUESTIONS
from app.services.assessment import LEVEL_LABELS

SMS_LIMIT = 160

INTRO = {
    "en": "ENDOSIGNAL symptom check (17 short questions). Reply STOP anytime to cancel.",
    "sw": "ENDOSIGNAL: maswali 17 mafupi ya dalili. Jibu STOP wakati wowote kusitisha.",
}
INVALID_HINT = {"en": "Invalid reply. ", "sw": "Jibu si sahihi. "}
_YESNO_SUFFIX = {"en": "\n1. Yes 2. No", "sw": "\n1. Ndiyo 2. Hapana"}
_NUMBER_SUFFIX = {"en": "\nReply {min}-{max}", "sw": "\nJibu {min}-{max}"}

# SMS order: red flags first, so an urgent answer ends the check early. The wording,
# type and range come only from app.questions (sms_en / sms_sw).
STEP_ORDER = [
    "sudden_severe_pain", "missed_period_with_pain", "fever_with_pelvic_pain",
    "heavy_bleeding_with_dizziness",
    "age", "chronic_pain_level", "disabling_period_pain", "pelvic_pain_between_periods",
    "pain_during_sex", "pain_passing_urine_or_stool", "heavy_bleeding", "irregular_periods",
    "bloating_or_nausea", "family_history", "infertility", "hormone_abnormality",
    "days_missed_per_month",
]


def _compose(index: int, question: str, step: dict, lang: str) -> str:
    if step["type"] == "yesno":
        suffix = _YESNO_SUFFIX[lang]
    else:
        suffix = _NUMBER_SUFFIX[lang].format(min=step["min"], max=step["max"])
    return f"({index + 1}/{len(STEP_ORDER)}) {question}{suffix}"


def _build_flow() -> list[dict]:
    by_key = {q["key"]: q for q in QUESTIONS}
    assert sorted(STEP_ORDER) == sorted(by_key), "STEP_ORDER must list every question once"
    flow = []
    for key in STEP_ORDER:
        q = by_key[key]
        flow.append({
            "key": key,
            "group": "red_flags" if q["section"] == "urgent" else "answers",
            "type": q["type"],
            "min": None if q["type"] == "yesno" else q["min"],
            "max": None if q["type"] == "yesno" else q["max"],
            "q_en": q["sms_en"],
            "q_sw": q["sms_sw"],
        })
    return flow


SYMPTOM_FLOW = _build_flow()
RED_FLAG_KEYS = [s["key"] for s in SYMPTOM_FLOW if s["group"] == "red_flags"]


def format_question(step: dict, lang: str) -> str:
    lang = lang if lang in INTRO else "en"
    return _compose(SYMPTOM_FLOW.index(step), step[f"q_{lang}"], step, lang)


def first_message(lang: str) -> str:
    lang = lang if lang in INTRO else "en"
    return f"{INTRO[lang]}\n{format_question(SYMPTOM_FLOW[0], lang)}"


def parse_reply(step: dict, reply: str) -> Optional[Union[bool, int, float]]:
    """Return the value to store, or None if the reply is invalid.

    Red flags are stored as booleans, yes/no model fields as 1/0.
    """
    value = reply.strip().lower().rstrip(".")
    if step["type"] == "yesno":
        if value in ("1", "yes", "ndiyo", "ndio"):
            return True if step["group"] == "red_flags" else 1
        if value in ("2", "no", "hapana"):
            return False if step["group"] == "red_flags" else 0
        return None
    pattern = r"[0-9]{1,2}([.,][0-9]+)?" if step["type"] == "scale" else r"[0-9]{1,2}"
    if not re.fullmatch(pattern, value):
        return None
    number: Any = float(value.replace(",", ".")) if step["type"] == "scale" else int(value)
    return number if step["min"] <= number <= step["max"] else None


# --- All other SMS texts. None of them may contain a patient's answers. ---

_SMS = {
    "en": {
        "not_registered": "Phone not registered. Dial {code} to register.",
        "no_session": "No active symptom check. Dial {code} and choose 1, or reply START.",
        "in_progress": "You already have a symptom check in progress. Reply to the last SMS, "
                       "or send STOP to cancel.",
        "cancelled": "Your symptom check is cancelled. Reply START or dial {code} to begin again.",
        "help": "ENDOSIGNAL commands: START new check, STOP cancel, STATUS last result, "
                "HELP this list.",
        "too_many_invalid": "Too many invalid replies. Reply START or dial {code} to try again.",
        "status": "Last result: {level}. Ref {ref}. Show this code to your clinician.",
        "no_results": "No results yet.",
        "ref_code": "ENDOSIGNAL: Your reference code is {ref}. Show this code to your "
                    "clinician. Not a diagnosis.",
        "urgent": "ENDOSIGNAL: Some answers need urgent attention. Please go to the nearest "
                  "health facility TODAY. Ref {ref}. Not a diagnosis.",
        "result": "ENDOSIGNAL: {label}. Ref {ref}. {step} Show this code. "
                  "Not a diagnosis.",
        "urgent_unsaved": "ENDOSIGNAL: Some answers need urgent attention. Please go to the "
                          "nearest health facility TODAY. Not a diagnosis.",
        "save_failed": "ENDOSIGNAL: We could not finish your summary. Please reply 1 in a few "
                       "minutes to try again.",
    },
    "sw": {
        "not_registered": "Nambari haijasajiliwa. Piga {code} kujisajili.",
        "no_session": "Hakuna ukaguzi unaoendelea. Piga {code} uchague 1, au jibu START.",
        "in_progress": "Una ukaguzi wa dalili unaoendelea. Jibu SMS ya mwisho, au tuma STOP "
                       "kusitisha.",
        "cancelled": "Ukaguzi wako umesitishwa. Jibu START au piga {code} kuanza tena.",
        "help": "Amri za ENDOSIGNAL: START anza, STOP sitisha, STATUS matokeo ya mwisho, "
                "HELP orodha hii.",
        "too_many_invalid": "Majibu mengi si sahihi. Jibu START au piga {code} kujaribu tena.",
        "status": "Matokeo ya mwisho: {level}. Nambari {ref}. Mwonyeshe daktari nambari hii.",
        "no_results": "Bado hakuna matokeo.",
        "ref_code": "ENDOSIGNAL: Nambari yako ni {ref}. Mwonyeshe daktari nambari hii. "
                    "Huu si utambuzi wa ugonjwa.",
        "urgent": "ENDOSIGNAL: Baadhi ya majibu yanahitaji huduma ya haraka. Nenda kituo cha "
                  "afya LEO. Nambari {ref}. Si utambuzi wa ugonjwa.",
        "result": "ENDOSIGNAL: {label}. Nambari {ref}. {step} Mwonyeshe daktari nambari. "
                  "Si utambuzi.",
        "urgent_unsaved": "ENDOSIGNAL: Baadhi ya majibu yanahitaji huduma ya haraka. Nenda "
                          "kituo cha afya LEO. Si utambuzi wa ugonjwa.",
        "save_failed": "ENDOSIGNAL: Hatukuweza kukamilisha muhtasari. Jibu 1 baada ya dakika "
                       "chache kujaribu tena.",
    },
}

# Next step per level, as a full sentence. "low" must never sound like an all-clear.
# Kiswahili NEEDS REVIEW BY A FLUENT CLINICIAN.
NEXT_STEP = {
    "en": {"high": "Please book a gynaecology review.",
           "moderate": "Please discuss it with a clinician at your next visit.",
           "low": "Pain that affects your life is not normal: please see a clinician."},
    "sw": {"high": "Tafadhali panga kumwona daktari wa wanawake.",
           "moderate": "Tafadhali zungumza na daktari katika ziara ijayo.",
           "low": "Maumivu yanayoathiri maisha yako si ya kawaida: mwone daktari."},
}

# Patient-facing labels (display only; the API keeps low | moderate | high | urgent).
# Same wording as the web (frontend/lib/i18n.ts levelNames) and the PDF.
LEVEL_NAMES = {
    "en": dict(LEVEL_LABELS),
    "sw": {"low": "Uwezekano mdogo", "moderate": "Uwezekano wa wastani",
           "high": "Uwezekano mkubwa", "urgent": "Dharura"},
}


def sms_text(lang: str, key: str, **values: str) -> str:
    return _SMS.get(lang, _SMS["en"])[key].format(**values)
