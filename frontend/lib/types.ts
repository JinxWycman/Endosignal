export type Level = "low" | "moderate" | "high" | "urgent";
export type Channel = "web" | "ussd";
export type ClinicianStatus = "new" | "reviewed" | "referred";

export type ModelAnswers = {
  age: number;
  chronic_pain_level: number;
  irregular_periods: number;
  infertility: number;
  hormone_abnormality: number;
  disabling_period_pain: number;
  pelvic_pain_between_periods: number;
  heavy_bleeding: number;
  pain_during_sex: number;
  pain_passing_urine_or_stool: number;
  bloating_or_nausea: number;
  family_history: number;
  days_missed_per_month: number;
};

export type RedFlags = {
  sudden_severe_pain: boolean;
  missed_period_with_pain: boolean;
  fever_with_pelvic_pain: boolean;
  heavy_bleeding_with_dizziness: boolean;
};

export type Strength = "a_lot" | "somewhat";

export type TopFactor = {
  feature: string;
  label: string;
  impact: number; // SHAP log-odds: clinician view only
  strength: Strength; // plain-language strength for patients (impact >= 0.5 = "a_lot")
};

export type AssessmentResult = {
  ref_code: string;
  channel: Channel;
  created_at: string;
  urgent: boolean;
  urgent_reasons: string[];
  level: Level;
  probability: number | null;
  top_factors: TopFactor[];
  advice: string;
  clinician_suggestions: string[];
  // Partial: a USSD check that exits early on a red flag has no model answers.
  answers: Partial<ModelAnswers>;
  red_flags: Partial<RedFlags>;
  status: ClinicianStatus;
};

export type Question = {
  key: keyof ModelAnswers | keyof RedFlags;
  text_en: string;
  text_sw: string;
  // Same meaning, plain ASCII, used by the SMS channel.
  sms_en?: string;
  sms_sw?: string;
  type: "yesno" | "scale" | "int";
  min: number;
  max: number;
  section: "about" | "pain" | "body" | "life" | "urgent";
};

export type AssessmentRequest = {
  channel: "web";
  answers: ModelAnswers;
  red_flags: RedFlags;
};
