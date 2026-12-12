"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { api, errorStatus } from "../../../lib/api";
import { bundledQuestions } from "../../../lib/questions";
import { AssessmentResult, ClinicianStatus } from "../../../lib/types";
import ClinicianGuard, { ClinicianHeader, getClinicianKey, signOut } from "../../../components/ClinicianGuard";
import FactorChart from "../../../components/FactorChart";
import LevelBadge from "../../../components/LevelBadge";

const ANSWER_LABELS: Record<string, string> = {
  age: "Age", chronic_pain_level: "Usual pelvic or period pain", irregular_periods: "Irregular periods",
  infertility: "Difficulty getting pregnant", hormone_abnormality: "Known hormone abnormality",
  disabling_period_pain: "Period pain that stops daily activities", pelvic_pain_between_periods: "Pelvic pain between periods",
  heavy_bleeding: "Heavy bleeding during periods", pain_during_sex: "Pain during or after sex",
  pain_passing_urine_or_stool: "Pain passing urine or stool during periods", bloating_or_nausea: "Bloating or nausea around periods",
  family_history: "Family history of endometriosis", days_missed_per_month: "Days of work or school missed per month",
};
const RED_FLAG_LABELS: Record<string, string> = {
  sudden_severe_pain: "Sudden severe pelvic pain", missed_period_with_pain: "Missed period with pelvic pain",
  fever_with_pelvic_pain: "Fever with pelvic pain", heavy_bleeding_with_dizziness: "Heavy bleeding with dizziness",
};
const MODEL_KEYS = bundledQuestions.filter((q) => q.section !== "urgent").map((q) => q.key);
const STATUSES: { value: ClinicianStatus; label: string }[] = [
  { value: "new", label: "New" }, { value: "reviewed", label: "Reviewed" }, { value: "referred", label: "Referred" },
];

function formatAnswer(key: string, value: number) {
  if (key === "age") return `${value} years`;
  if (key === "chronic_pain_level") return `${value} / 10`;
  if (key === "days_missed_per_month") return `${value} day${value === 1 ? "" : "s"}`;
  return value === 1 ? "Yes" : "No";
}

type State = { kind: "loading" } | { kind: "ready"; result: AssessmentResult } | { kind: "missing" } | { kind: "error"; message: string };

function CaseContent() {
  const { ref } = useParams<{ ref: string }>();
  const router = useRouter();
  const [state, setState] = useState<State>({ kind: "loading" });
  const [saving, setSaving] = useState<ClinicianStatus | null>(null);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const key = getClinicianKey();
    if (!key) return; // ClinicianGuard sends the user to sign in
    api.getClinicianCase(ref, key)
      .then((result) => setState({ kind: "ready", result }))
      .catch((err) => {
        if (errorStatus(err) === 401) signOut(router);
        else setState(errorStatus(err) === 404 ? { kind: "missing" } : { kind: "error", message: err instanceof Error ? err.message : "Unable to load case." });
      });
  }, [ref, router]);

  const updateStatus = async (status: ClinicianStatus) => {
    const key = getClinicianKey();
    if (!key || state.kind !== "ready" || state.result.status === status) return;
    setSaving(status);
    setNotice("");
    try {
      const updated = await api.updateStatus(ref, status, key);
      setState({ kind: "ready", result: updated });
      setNotice(`Marked as ${status}.`);
    } catch (err) {
      if (errorStatus(err) === 401) signOut(router);
      else setNotice(err instanceof Error ? err.message : "Unable to update status.");
    } finally {
      setSaving(null);
    }
  };

  const back = <Link href="/clinician/queue" className="text-slate-600 hover:text-plum">← Back to queue</Link>;

  if (state.kind !== "ready") {
    return (
      <ClinicianGuard>
        <div className="min-h-screen bg-[#f8f5f7]">
          <ClinicianHeader right={back} />
          <main className="mx-auto max-w-xl p-10 text-center">
            {state.kind === "loading" && <p className="text-slate-600">Loading case…</p>}
            {state.kind === "missing" && <><h1 className="text-2xl font-bold text-slate-900">No assessment {ref.toUpperCase()}</h1><p className="mt-2 text-slate-600">Check the reference code with the patient.</p></>}
            {state.kind === "error" && <p className="font-semibold text-red-700">{state.message}</p>}
          </main>
        </div>
      </ClinicianGuard>
    );
  }

  const result = state.result;
  const answers = result.answers as Record<string, number>;
  const answeredKeys = MODEL_KEYS.filter((key) => key in answers);

  return (
    <ClinicianGuard>
      <div className="min-h-screen bg-[#f8f5f7]">
        <ClinicianHeader right={back} />
        <main className="mx-auto max-w-7xl px-5 py-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-sm text-slate-500">{result.channel === "web" ? "Web" : "USSD"} submission · {new Date(result.created_at).toLocaleString()}</p>
              <h1 className="mt-1 font-mono text-3xl font-bold text-slate-900">{result.ref_code}</h1>
            </div>
            <div>
              <p className="mb-1.5 text-xs font-bold uppercase text-slate-500">Status</p>
              <div className="flex rounded-full border border-slate-200 bg-white p-1" role="group" aria-label="Case status">
                {STATUSES.map(({ value, label }) => (
                  <button key={value} type="button" aria-pressed={result.status === value} disabled={saving !== null} onClick={() => updateStatus(value)} className={`rounded-full px-4 py-2 text-sm font-bold transition disabled:cursor-wait ${result.status === value ? "bg-plum text-white" : "text-slate-600 hover:bg-rose-50"}`}>
                    {saving === value ? "Saving…" : label}
                  </button>
                ))}
              </div>
            </div>
          </div>
          {notice && <p className="mt-4 text-sm font-semibold text-plum" role="status">{notice}</p>}

          {result.urgent && (
            <section className="mt-6 rounded-2xl border-2 border-red-300 bg-red-50 p-5" role="alert">
              <h2 className="font-bold text-red-900">Urgent: red-flag rule triggered (model not used)</h2>
              <ul className="mt-3 list-disc pl-5 text-red-800">{result.urgent_reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
            </section>
          )}

          <div className="mt-6 grid gap-5 lg:grid-cols-[.7fr_1.3fr]">
            <section className="rounded-2xl border border-slate-200 bg-white p-6">
              <LevelBadge level={result.level} />
              <p className="mt-5 text-sm font-bold text-slate-500">Model probability</p>
              <p className="text-5xl font-bold text-plum">{result.probability === null ? "—" : `${Math.round(result.probability * 100)}%`}</p>
              <p className="mt-3 text-xs text-slate-500">Thresholds: low &lt; 35%, moderate 35–59%, high ≥ 60%.</p>
            </section>
            <section className="rounded-2xl border border-slate-200 bg-white p-6">
              <h2 className="font-bold text-slate-900">Top contributing factors</h2>
              <FactorChart factors={result.top_factors} showValues emptyText={result.urgent ? "Not computed: red-flag rules override the model." : "No factor raised the estimate above the baseline."} hint="SHAP contribution to the log-odds, relative to the training population." />
            </section>
          </div>

          <div className="mt-5 grid gap-5 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-200 bg-white p-6">
              <h2 className="font-bold text-slate-900">Suggestions for consideration</h2>
              {result.clinician_suggestions.length
                ? <ul className="mt-4 space-y-2 text-sm text-slate-700">{result.clinician_suggestions.map((s) => <li key={s} className="flex gap-2"><span className="text-plum">›</span>{s}</li>)}</ul>
                : <p className="mt-4 text-sm text-slate-500">No specific suggestions at this level. Use clinical judgement.</p>}
            </section>
            <section className="rounded-2xl border border-slate-200 bg-white p-6">
              <h2 className="font-bold text-slate-900">Red flags</h2>
              <div className="mt-4 space-y-2">
                {Object.keys(RED_FLAG_LABELS).map((key) => {
                  const value = result.red_flags[key as keyof typeof result.red_flags];
                  return (
                    <div key={key} className="flex justify-between gap-4 text-sm">
                      <span>{RED_FLAG_LABELS[key]}</span>
                      <strong className={value ? "text-red-700" : "text-slate-400"}>{value === undefined ? "Not asked" : value ? "Yes" : "No"}</strong>
                    </div>
                  );
                })}
              </div>
            </section>
          </div>

          <section className="mt-5 overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <h2 className="p-6 pb-3 font-bold text-slate-900">Symptom answers</h2>
            {answeredKeys.length ? (
              <table className="w-full text-left">
                <tbody>
                  {answeredKeys.map((key) => (
                    <tr key={key} className="border-t border-slate-100">
                      <td className="p-4 text-sm text-slate-600">{ANSWER_LABELS[key] || key}</td>
                      <td className={`p-4 text-right font-bold ${answers[key] === 1 && !["age", "chronic_pain_level", "days_missed_per_month"].includes(key) ? "text-plum" : "text-slate-900"}`}>{formatAnswer(key, answers[key])}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="px-6 pb-6 text-sm text-slate-500">Symptom questions were not asked: the check stopped early because a red flag was reported.</p>
            )}
          </section>

          <div className="mt-5 flex flex-wrap items-center gap-4">
            <a href={api.reportUrl(result.ref_code)} target="_blank" rel="noopener noreferrer" className="rounded-full border-2 border-plum bg-white px-6 py-3 font-bold text-plum hover:bg-rose-50">Open PDF report</a>
            <p className="text-xs text-slate-500">Decision support only. Not a diagnosis. Model trained on simulated data.</p>
          </div>
        </main>
      </div>
    </ClinicianGuard>
  );
}

export default function CasePage() {
  return <Suspense fallback={<main className="min-h-screen p-10 text-center">Loading case…</main>}><CaseContent /></Suspense>;
}
