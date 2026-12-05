// Fallback copy of GET /api/questions (backend/app/questions.py is the source of truth).
// Used only if the API cannot be reached, and in mock mode.
import { Question } from "./types";

export const bundledQuestions: Question[] = [
  {"key": "age", "text_en": "How old are you?", "text_sw": "Una umri gani?", "type": "int", "min": 18, "max": 49, "section": "about"},
  {"key": "chronic_pain_level", "text_en": "On a scale of 0–10, how would you rate your usual pelvic or period pain?", "text_sw": "Kwa kiwango cha 0–10, unatathmini vipi maumivu yako ya kawaida ya nyonga au hedhi?", "type": "scale", "min": 0, "max": 10, "section": "pain"},
  {"key": "disabling_period_pain", "text_en": "Does period pain ever stop you from doing daily activities?", "text_sw": "Je, maumivu ya hedhi yanakuzuia kufanya shughuli za kila siku?", "type": "yesno", "min": 0, "max": 1, "section": "pain"},
  {"key": "pelvic_pain_between_periods", "text_en": "Do you have pelvic pain between periods?", "text_sw": "Je, una maumivu ya nyonga kati ya hedhi?", "type": "yesno", "min": 0, "max": 1, "section": "pain"},
  {"key": "pain_during_sex", "text_en": "Do you experience pain during or after sex?", "text_sw": "Je, unahisi maumivu wakati au baada ya ngono?", "type": "yesno", "min": 0, "max": 1, "section": "pain"},
  {"key": "pain_passing_urine_or_stool", "text_en": "Do you have pain when passing urine or stool, especially during your period?", "text_sw": "Je, una maumivu unapokojoa au kwenda haja kubwa, hasa wakati wa hedhi?", "type": "yesno", "min": 0, "max": 1, "section": "pain"},
  {"key": "irregular_periods", "text_en": "Are your periods irregular?", "text_sw": "Je, hedhi yako haina utaratibu?", "type": "yesno", "min": 0, "max": 1, "section": "body"},
  {"key": "heavy_bleeding", "text_en": "Do you have unusually heavy bleeding during your period?", "text_sw": "Je, una damu nyingi sana wakati wa hedhi?", "type": "yesno", "min": 0, "max": 1, "section": "body"},
  {"key": "bloating_or_nausea", "text_en": "Do you often experience bloating or nausea around your period?", "text_sw": "Je, mara nyingi unahisi kuvimba au kichefuchefu karibu na hedhi yako?", "type": "yesno", "min": 0, "max": 1, "section": "body"},
  {"key": "hormone_abnormality", "text_en": "Have you ever been told you have a hormone abnormality?", "text_sw": "Je, umewahi kuambiwa una tatizo la homoni?", "type": "yesno", "min": 0, "max": 1, "section": "body"},
  {"key": "infertility", "text_en": "Have you had difficulty getting pregnant (if you have tried)?", "text_sw": "Je, umekuwa na ugumu wa kupata mimba (kama umejaribu)?", "type": "yesno", "min": 0, "max": 1, "section": "life"},
  {"key": "family_history", "text_en": "Does anyone in your close family have endometriosis?", "text_sw": "Je, mtu yeyote katika familia yako ya karibu ana endometriosis?", "type": "yesno", "min": 0, "max": 1, "section": "life"},
  {"key": "days_missed_per_month", "text_en": "How many days per month do you miss work or school because of period symptoms?", "text_sw": "Unakosa siku ngapi kwa mwezi kazini au shuleni kwa sababu ya dalili za hedhi?", "type": "int", "min": 0, "max": 31, "section": "life"},
  {"key": "sudden_severe_pain", "text_en": "Are you experiencing sudden, severe pelvic pain right now?", "text_sw": "Je, unahisi maumivu makali ya ghafla ya nyonga sasa hivi?", "type": "yesno", "min": 0, "max": 1, "section": "urgent"},
  {"key": "missed_period_with_pain", "text_en": "Have you missed a period AND have pelvic pain?", "text_sw": "Je, umekosa hedhi NA una maumivu ya nyonga?", "type": "yesno", "min": 0, "max": 1, "section": "urgent"},
  {"key": "fever_with_pelvic_pain", "text_en": "Do you have a fever together with pelvic pain?", "text_sw": "Je, una homa pamoja na maumivu ya nyonga?", "type": "yesno", "min": 0, "max": 1, "section": "urgent"},
  {"key": "heavy_bleeding_with_dizziness", "text_en": "Are you having heavy bleeding with dizziness or feeling faint?", "text_sw": "Je, una damu nyingi pamoja na kizunguzungu au kuhisi unazimia?", "type": "yesno", "min": 0, "max": 1, "section": "urgent"},
];
