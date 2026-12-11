"""The 17-question SMS flow and every SMS text.

Keep texts plain ASCII: other characters shrink an SMS from 160 to 70 characters.
"""

import re
from typing import Any, Optional, Union

from app.questions import QUESTIONS

SMS_LIMIT = 160

INTRO = {
    "en": "ENDOSIGNAL symptom check (17 short questions). Reply STOP anytime to cancel.",
    "sw": "ENDOSIGNAL: maswali 17 mafupi ya dalili. Jibu STOP wakati wowote kusitisha.",
}
INVALID_HINT = {"en": "Invalid reply. ", "sw": "Jibu si sahihi. "}
_YESNO_SUFFIX = {"en": "\n1. Yes 2. No", "sw": "\n1. Ndiyo 2. Hapana"}
_NUMBER_SUFFIX = {"en": "\nReply {min}-{max}", "sw": "\nJibu {min}-{max}"}

# (key, group, type, min, max, English, Kiswahili). Order matters: red flags first.
_STEPS = [
    ("sudden_severe_pain", "red_flags", "yesno", None, None,
     "Do you have sudden, severe pelvic pain right now?",
     "Una maumivu makali ya ghafla ya nyonga sasa?"),
    ("missed_period_with_pain", "red_flags", "yesno", None, None,
     "Have you missed a period and now have pain?",
     "Umekosa hedhi na sasa una maumivu?"),
    ("fever_with_pelvic_pain", "red_flags", "yesno", None, None,
     "Do you have a fever together with pelvic pain?",
     "Una homa pamoja na maumivu ya nyonga?"),
    ("heavy_bleeding_with_dizziness", "red_flags", "yesno", None, None,
     "Are you bleeding heavily and feeling dizzy or faint?",
     "Unatokwa na damu nyingi na kuhisi kizunguzungu?"),
    ("age", "answers", "int", 18, 49,
     "How old are you (years)?",
     "Una miaka mingapi?"),
    ("chronic_pain_level", "answers", "scale", 0, 10,
     "Rate your pain from 0 (none) to 10 (worst).",
     "Kadiria maumivu yako: 0 (hakuna) hadi 10 (makali zaidi)."),
    ("disabling_period_pain", "answers", "yesno", None, None,
     "Does period pain stop your daily activities?",
     "Maumivu ya hedhi hukuzuia kufanya shughuli za kila siku?"),
    ("pelvic_pain_between_periods", "answers", "yesno", None, None,
     "Do you have pelvic pain between periods?",
     "Una maumivu ya nyonga kati ya hedhi?"),
    ("pain_during_sex", "answers", "yesno", None, None,
     "Do you have pain during sex?",
     "Unapata maumivu wakati wa ngono?"),
    ("pain_passing_urine_or_stool", "answers", "yesno", None, None,
     "Is it painful to pass urine or stool?",
     "Unapata maumivu unapokojoa au kwenda haja kubwa?"),
    ("heavy_bleeding", "answers", "yesno", None, None,
     "Are your periods very heavy?",
     "Hedhi yako huwa nzito sana?"),
    ("irregular_periods", "answers", "yesno", None, None,
     "Are your periods irregular?",
     "Hedhi yako haiji kwa mpangilio?"),
    ("bloating_or_nausea", "answers", "yesno", None, None,
     "Do you often have bloating or nausea?",
     "Mara nyingi tumbo hujaa au unahisi kichefuchefu?"),
    ("family_history", "answers", "yesno", None, None,
     "Has a close female relative had endometriosis or severe period pain?",
     "Ndugu wa kike wa karibu ana endometriosis au maumivu makali ya hedhi?"),
    ("infertility", "answers", "yesno", None, None,
     "Have you had difficulty getting pregnant?",
     "Umewahi kupata shida kushika mimba?"),
    ("hormone_abnormality", "answers", "yesno", None, None,
     "Have you been told you have a hormone problem?",
     "Umewahi kuambiwa una tatizo la homoni?"),
    ("days_missed_per_month", "answers", "int", 0, 31,
     "How many days a month do you miss work or school due to symptoms?",
     "Siku ngapi kwa mwezi unakosa kazi au shule kwa sababu ya dalili?"),
]

RED_FLAG_KEYS = [s[0] for s in _STEPS if s[1] == "red_flags"]


def _compose(index: int, question: str, step: dict, lang: str) -> str:
    if step["type"] == "yesno":
        suffix = _YESNO_SUFFIX[lang]
    else:
        suffix = _NUMBER_SUFFIX[lang].format(min=step["min"], max=step["max"])
    return f"({index + 1}/{len(_STEPS)}) {question}{suffix}"


def _backend_text(key: str, lang: str) -> Optional[str]:
    for q in QUESTIONS:
        get = q.get if isinstance(q, dict) else lambda name, obj=q: getattr(obj, name, None)
        if get("key") == key:
            return get(f"text_{lang}")
    return None


def _build_flow() -> list[dict]:
    """Use the backend question text when it fits in one SMS, else our short one."""
    flow = []
    for index, (key, group, kind, low, high, q_en, q_sw) in enumerate(_STEPS):
        step = {"key": key, "group": group, "type": kind, "min": low, "max": high,
                "q_en": q_en, "q_sw": q_sw}
        for lang in ("en", "sw"):
            candidate = _backend_text(key, lang)
            # Leave room for the intro (first SMS) or the "invalid reply" hint.
            extra = len(INTRO[lang]) + 1 if index == 0 else len(INVALID_HINT[lang])
            if (candidate and candidate.isascii()
                    and extra + len(_compose(index, candidate, step, lang)) <= SMS_LIMIT):
                step[f"q_{lang}"] = candidate
        flow.append(step)
    return flow


SYMPTOM_FLOW = _build_flow()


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
        "result": "ENDOSIGNAL: Your summary is ready. Ref {ref}. Suggested next step: {step}. "
                  "Show this code to your clinician. Not a diagnosis.",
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
        "result": "ENDOSIGNAL: Muhtasari wako uko tayari. Nambari {ref}. Hatua inayofuata: "
                  "{step}. Mwonyeshe daktari nambari hii. Si utambuzi wa ugonjwa.",
        "urgent_unsaved": "ENDOSIGNAL: Baadhi ya majibu yanahitaji huduma ya haraka. Nenda "
                          "kituo cha afya LEO. Si utambuzi wa ugonjwa.",
        "save_failed": "ENDOSIGNAL: Hatukuweza kukamilisha muhtasari. Jibu 1 baada ya dakika "
                       "chache kujaribu tena.",
    },
}

NEXT_STEP = {
    "en": {"high": "book a gynaecology review",
           "moderate": "discuss with a clinician at your next visit",
           "low": "see a clinician if pain affects your life"},
    "sw": {"high": "panga kumwona daktari wa wanawake",
           "moderate": "zungumza na daktari katika ziara ijayo",
           "low": "mwone daktari maumivu yakiathiri maisha yako"},
}

LEVEL_NAMES = {
    "en": {"low": "Low", "moderate": "Moderate", "high": "High", "urgent": "Urgent"},
    "sw": {"low": "Chini", "moderate": "Wastani", "high": "Juu", "urgent": "Dharura"},
}


def sms_text(lang: str, key: str, **values: str) -> str:
    return _SMS.get(lang, _SMS["en"])[key].format(**values)
