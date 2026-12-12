// Demo data for NEXT_PUBLIC_USE_MOCKS=true. Text mirrors the backend's real output.
import { AssessmentResult, Question } from "./types";
import { bundledQuestions } from "./questions";

const lowAnswers = { age: 31, chronic_pain_level: 3, irregular_periods: 0, infertility: 0, hormone_abnormality: 0, disabling_period_pain: 0, pelvic_pain_between_periods: 0, heavy_bleeding: 0, pain_during_sex: 0, pain_passing_urine_or_stool: 0, bloating_or_nausea: 1, family_history: 0, days_missed_per_month: 1 };
const highAnswers = { age: 28, chronic_pain_level: 8, irregular_periods: 1, infertility: 0, hormone_abnormality: 1, disabling_period_pain: 1, pelvic_pain_between_periods: 1, heavy_bleeding: 1, pain_during_sex: 1, pain_passing_urine_or_stool: 0, bloating_or_nausea: 1, family_history: 1, days_missed_per_month: 5 };
const noFlags = { sudden_severe_pain: false, missed_period_with_pain: false, fever_with_pelvic_pain: false, heavy_bleeding_with_dizziness: false };
const NOT_DX = " This is not a diagnosis.";

export const mockResults: AssessmentResult[] = [
  {
    ref_code: "ES-7KQ2-M4HD", channel: "web", created_at: "2026-12-04T19:10:00Z", urgent: false, urgent_reasons: [], level: "high", probability: 0.78,
    top_factors: [
      { feature: "disabling_period_pain", label: "Period pain that stops daily activities", impact: 0.61, strength: "a_lot" },
      { feature: "chronic_pain_level", label: "Usual pelvic or period pain level", impact: 0.48, strength: "somewhat" },
      { feature: "pelvic_pain_between_periods", label: "Pelvic pain between periods", impact: 0.33, strength: "somewhat" },
      { feature: "pain_during_sex", label: "Pain during or after sex", impact: 0.21, strength: "somewhat" },
    ],
    advice: "Your symptom pattern suggests a gynaecology assessment. Take your report to a clinician." + NOT_DX,
    clinician_suggestions: ["Consider gynaecology referral", "Consider pelvic ultrasound", "Assess impact on daily life, work and school", "Ask about deep pain during or after sex"],
    answers: highAnswers, red_flags: noFlags, status: "new",
  },
  {
    ref_code: "ES-L9M4-T2XA", channel: "web", created_at: "2026-12-04T18:25:00Z", urgent: false, urgent_reasons: [], level: "low", probability: 0.21,
    top_factors: [{ feature: "bloating_or_nausea", label: "Bloating or nausea around periods", impact: 0.12, strength: "somewhat" }],
    advice: "Your answers match fewer of the common signs. Pain that affects your life is not normal: please see a clinician." + NOT_DX,
    clinician_suggestions: [], answers: lowAnswers, red_flags: noFlags, status: "reviewed",
  },
  {
    ref_code: "ES-U2P8-K7RC", channel: "ussd", created_at: "2026-12-04T20:02:00Z", urgent: true,
    urgent_reasons: ["Sudden severe pelvic pain (possible surgical emergency)", "Heavy bleeding with dizziness (possible haemorrhage)"],
    level: "urgent", probability: null, top_factors: [],
    advice: "Some of your answers need urgent attention. Please go to the nearest health facility today." + NOT_DX,
    clinician_suggestions: ["Assess same day: consider ectopic pregnancy, pelvic infection or haemorrhage as indicated"],
    answers: {}, red_flags: { ...noFlags, sudden_severe_pain: true, heavy_bleeding_with_dizziness: true }, status: "new",
  },
];

export const mockQuestions: Question[] = bundledQuestions;
export const mockConfig = { sms_enabled: false, ussd_enabled: true };

const moderate = (base: AssessmentResult, extra: Partial<AssessmentResult>): AssessmentResult => ({
  ...base, level: "moderate",
  advice: "Some of your symptoms are worth discussing with a clinician. Take your report to your next visit." + NOT_DX,
  clinician_suggestions: ["Review symptom diary over 2–3 cycles", "Consider trial of first-line pain management"],
  ...extra,
});

export const mockQueue: AssessmentResult[] = [
  mockResults[2],
  mockResults[0],
  { ...mockResults[0], ref_code: "ES-3XV7", channel: "ussd", created_at: "2026-12-04T16:30:00Z", probability: 0.69, status: "referred" },
  { ...mockResults[0], ref_code: "ES-C5JK-W8EB", channel: "ussd", created_at: "2026-12-04T14:10:00Z", probability: 0.64 },
  moderate(mockResults[1], { ref_code: "ES-M7QX-N3PL", created_at: "2026-12-03T20:45:00Z", probability: 0.52, status: "reviewed" }),
  moderate(mockResults[1], { ref_code: "ES-A4RN-H6ZV", channel: "ussd", created_at: "2026-12-04T17:40:00Z", probability: 0.48, status: "new" }),
  mockResults[1],
  { ...mockResults[1], ref_code: "ES-D2FH-Q5YG", created_at: "2026-12-04T13:20:00Z", probability: 0.17, status: "new" },
];
