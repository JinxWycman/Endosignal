"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, errorStatus } from "../../lib/api";
import { useT } from "../../lib/i18n";
import { bundledQuestions } from "../../lib/questions";
import { AssessmentRequest, ModelAnswers, Question, RedFlags } from "../../lib/types";
import LanguageToggle from "../../components/LanguageToggle";
import ProgressBar from "../../components/ProgressBar";
import QuestionStep from "../../components/QuestionStep";
import QuickExit from "../../components/QuickExit";

const SECTION_ORDER = ["about", "pain", "body", "life", "urgent"] as const;
const RED_FLAG_KEYS: (keyof RedFlags)[] = ["sudden_severe_pain", "missed_period_with_pain", "fever_with_pelvic_pain", "heavy_bleeding_with_dizziness"];

type Value = number | boolean;

function isValid(question: Question, value: Value | undefined) {
  if (question.type === "yesno") return typeof value === "boolean";
  if (typeof value !== "number" || Number.isNaN(value)) return false;
  if (question.type === "int" && !Number.isInteger(value)) return false;
  return value >= question.min && value <= question.max;
}

export default function CheckPage() {
  const router = useRouter();
  const t = useT();
  const [questions, setQuestions] = useState<Question[]>(bundledQuestions);
  const [sectionIndex, setSectionIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, Value>>({});
  const [showErrors, setShowErrors] = useState(false);
  const [loading, setLoading] = useState(false);
  const [agreed, setAgreed] = useState(false);
  const [error, setError] = useState("");

  // The API is the source of truth for wording; the bundled copy is a fallback.
  useEffect(() => { api.getQuestions().then(setQuestions).catch(() => setQuestions(bundledQuestions)); }, []);
  useEffect(() => { window.scrollTo({ top: 0, behavior: "smooth" }); }, [sectionIndex]);

  const sections = useMemo(() => SECTION_ORDER.filter((name) => questions.some((q) => q.section === name)), [questions]);
  const section = sections[sectionIndex];
  const currentQuestions = useMemo(() => questions.filter((q) => q.section === section), [questions, section]);
  const numberOf = (key: string) => questions.findIndex((q) => q.key === key) + 1;
  const isLast = sectionIndex === sections.length - 1;

  const setValue = (key: string, value: Value) => setAnswers((old) => ({ ...old, [key]: value }));

  const next = () => {
    if (!currentQuestions.every((q) => isValid(q, answers[q.key]))) {
      setShowErrors(true);
      setError(t.answerAll);
      return;
    }
    setShowErrors(false);
    setError("");
    setSectionIndex((old) => old + 1);
  };

  const submit = async () => {
    if (!agreed) {
      setError(t.privacyRequired);
      return;
    }
    const firstMissing = sections.findIndex((name) => questions.some((q) => q.section === name && !isValid(q, answers[q.key])));
    if (firstMissing !== -1) {
      setSectionIndex(firstMissing);
      setShowErrors(true);
      setError(t.answerAll);
      return;
    }
    setLoading(true);
    setError("");
    const model: Record<string, number> = {};
    const red: Record<string, boolean> = {};
    for (const q of questions) {
      const value = answers[q.key];
      if (RED_FLAG_KEYS.includes(q.key as keyof RedFlags)) red[q.key] = value === true;
      else model[q.key] = typeof value === "boolean" ? (value ? 1 : 0) : (value as number);
    }
    const body: AssessmentRequest = { channel: "web", answers: model as ModelAnswers, red_flags: red as RedFlags };
    try {
      const result = await api.createAssessment(body);
      router.push(`/result/${result.ref_code}`);
    } catch (err) {
      // status 0 = server unreachable: its message already says what to do.
      const detail = err instanceof Error ? err.message : "";
      setError(errorStatus(err) === 0 ? detail : `${t.submitFailed}${detail ? ` (${detail})` : ""}`);
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#fffafc]">
      <header className="mx-auto flex max-w-3xl items-center justify-between px-5 py-5">
        <Link href="/" className="font-black tracking-[0.14em] text-plum">ENDOSIGNAL</Link>
        <LanguageToggle />
      </header>
      <main className="mx-auto max-w-3xl px-5 pb-28 pt-3">
        <ProgressBar current={sectionIndex} total={sections.length} />
        <div className="mt-3 flex items-center justify-between text-sm text-slate-500">
          <span>{t.sectionOf(sectionIndex + 1, sections.length)}</span>
          <span className="font-semibold text-plum">{t.sections[section]}</span>
        </div>
        <section className="mt-6 rounded-3xl border border-rose-100 bg-white p-5 shadow-sm sm:p-8">
          {section === "urgent" && <p className="mb-6 rounded-xl bg-red-50 p-4 text-sm font-semibold text-red-800">{t.urgentIntro}</p>}
          <div className="space-y-9">
            {currentQuestions.map((question) => (
              <QuestionStep
                key={question.key}
                number={numberOf(question.key)}
                question={question}
                value={answers[question.key]}
                onChange={(value) => setValue(question.key, value)}
                invalid={showErrors && !isValid(question, answers[question.key])}
              />
            ))}
          </div>
          {isLast && (
            <div className="mt-8 rounded-2xl border border-rose-100 bg-rose-50/60 p-4">
              <h2 className="font-bold text-[#442836]">{t.privacyTitle}</h2>
              <p className="mt-2 text-sm leading-6 text-slate-700">{t.privacyBody}</p>
              <label className="mt-3 flex gap-2 text-sm font-semibold text-slate-800">
                <input type="checkbox" checked={agreed} onChange={(event) => { setAgreed(event.target.checked); setError(""); }} />
                {t.privacyAgree}
              </label>
            </div>
          )}
          {error && <p className="mt-6 rounded-xl bg-red-50 px-4 py-3 text-sm font-semibold text-red-700" role="alert">{error}</p>}
        </section>
        <div className="mt-5 flex justify-between gap-3">
          <button type="button" disabled={sectionIndex === 0 || loading} onClick={() => { setError(""); setShowErrors(false); setSectionIndex((old) => old - 1); }} className="rounded-full border border-rose-200 bg-white px-6 py-3 font-bold text-plum disabled:opacity-40">{t.back}</button>
          {isLast
            ? <button type="button" disabled={loading} onClick={submit} className="rounded-full bg-plum px-8 py-3 font-bold text-white disabled:opacity-60">{loading ? t.submitting : t.submit}</button>
            : <button type="button" onClick={next} className="rounded-full bg-plum px-8 py-3 font-bold text-white">{t.next}</button>}
        </div>
      </main>
      <QuickExit />
    </div>
  );
}
