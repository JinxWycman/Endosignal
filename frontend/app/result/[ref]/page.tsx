"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { api, errorStatus } from "../../../lib/api";
import { useLanguage } from "../../providers";
import { useT } from "../../../lib/i18n";
import { AssessmentResult } from "../../../lib/types";
import FactorChart from "../../../components/FactorChart";
import LanguageToggle from "../../../components/LanguageToggle";
import LevelBadge, { levelColor } from "../../../components/LevelBadge";
import QuickExit from "../../../components/QuickExit";
import UrgentCard from "../../../components/UrgentCard";

type State = { kind: "loading" } | { kind: "ready"; result: AssessmentResult } | { kind: "missing" } | { kind: "deleted" } | { kind: "error"; message: string };

function DeleteSection({ result, onDeleted }: { result: AssessmentResult; onDeleted: () => void }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [confirm, setConfirm] = useState("");
  const [pin, setPin] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const needsPin = result.channel === "ussd";

  const remove = async () => {
    setBusy(true);
    setMessage("");
    try {
      await api.deleteAssessment(result.ref_code, confirm, needsPin ? pin : undefined);
      onDeleted();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "");
      setBusy(false);
    }
  };

  if (!open) {
    return <button type="button" onClick={() => setOpen(true)} className="text-sm font-semibold text-slate-500 underline hover:text-plum">{t.deleteTitle}</button>;
  }
  return (
    <section className="w-full rounded-2xl border border-red-100 bg-white p-5 text-left">
      <h2 className="font-bold text-[#442836]">{t.deleteTitle}</h2>
      <p className="mt-2 text-sm text-slate-600">{t.deleteBody}</p>
      <div className="mt-4 flex flex-col gap-3 sm:flex-row">
        <input value={confirm} onChange={(event) => setConfirm(event.target.value)} placeholder="ES-XXXX-XXXX" aria-label={t.deleteConfirmLabel} autoComplete="off" className="min-w-0 flex-1 rounded-xl border border-slate-300 px-4 py-3 font-mono uppercase" />
        {needsPin && <input type="password" inputMode="numeric" maxLength={4} value={pin} onChange={(event) => setPin(event.target.value)} placeholder="PIN" aria-label={t.deletePinLabel} className="w-28 rounded-xl border border-slate-300 px-4 py-3" />}
        <button type="button" onClick={remove} disabled={busy || !confirm.trim() || (needsPin && pin.length !== 4)} className="rounded-xl bg-red-700 px-5 py-3 font-bold text-white disabled:opacity-50">{busy ? t.deleting : t.deleteButton}</button>
      </div>
      {needsPin && <p className="mt-2 text-xs text-slate-500">{t.deletePinLabel}</p>}
      {message && <p className="mt-3 text-sm font-semibold text-red-700" role="alert">{message}</p>}
    </section>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-[#fffafc]">
      <header className="mx-auto flex max-w-5xl items-center justify-between px-5 py-5">
        <Link href="/" className="font-black tracking-[0.14em] text-plum">ENDOSIGNAL</Link>
        <LanguageToggle />
      </header>
      <main className="mx-auto max-w-5xl px-5 pb-28">{children}</main>
      <QuickExit />
    </div>
  );
}

function Gauge({ probability, color, caption }: { probability: number; color: string; caption: string }) {
  const percent = Math.round(probability * 100);
  return (
    <div
      className="mx-auto mt-6 flex h-44 w-44 items-center justify-center rounded-full"
      style={{ background: `conic-gradient(${color} ${percent * 3.6}deg, #fde7ee 0deg)` }}
      role="img"
      aria-label={`${percent}% ${caption}`}
    >
      <div className="flex h-32 w-32 flex-col items-center justify-center rounded-full bg-white">
        <span className="text-4xl font-bold" style={{ color }}>{percent}%</span>
        <span className="px-2 text-center text-xs text-slate-500">{caption}</span>
      </div>
    </div>
  );
}

function ResultContent() {
  const { ref } = useParams<{ ref: string }>();
  const { language } = useLanguage();
  const t = useT();
  const [state, setState] = useState<State>({ kind: "loading" });
  const [smsEnabled, setSmsEnabled] = useState(false);
  const [phone, setPhone] = useState("");
  const [consent, setConsent] = useState(false);
  const [smsMessage, setSmsMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    api.getAssessment(ref)
      .then((result) => setState({ kind: "ready", result }))
      .catch((err) => setState(errorStatus(err) === 404 ? { kind: "missing" } : { kind: "error", message: err instanceof Error ? err.message : "" }));
    api.getConfig().then((config) => setSmsEnabled(config.sms_enabled)).catch(() => setSmsEnabled(false));
  }, [ref]);

  if (state.kind === "loading") return <Shell><p className="p-10 text-center text-slate-600">{t.loadingResult}</p></Shell>;
  if (state.kind === "deleted") {
    return (
      <Shell>
        <section className="mx-auto mt-10 max-w-lg rounded-3xl border border-rose-100 bg-white p-8 text-center">
          <h1 className="text-2xl font-bold text-[#442836]" role="status">{t.deleted}</h1>
          <Link href="/" className="mt-6 inline-block rounded-full bg-plum px-6 py-3 font-bold text-white">ENDOSIGNAL</Link>
        </section>
      </Shell>
    );
  }
  if (state.kind !== "ready") {
    return (
      <Shell>
        <section className="mx-auto mt-10 max-w-lg rounded-3xl border border-rose-100 bg-white p-8 text-center">
          <h1 className="text-2xl font-bold text-[#442836]">{t.notFoundTitle}</h1>
          <p className="mt-3 text-slate-600">{state.kind === "error" && state.message ? state.message : t.notFoundBody}</p>
          <Link href="/check" className="mt-6 inline-block rounded-full bg-plum px-6 py-3 font-bold text-white">{t.startNew}</Link>
        </section>
      </Shell>
    );
  }

  const result = state.result;
  // English uses the API's advice text; Kiswahili uses the matching translation.
  const advice = language === "en" ? result.advice : t.advice[result.level];

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(result.ref_code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {}
  };
  const sendSms = async () => {
    if (!consent || !phone.trim()) return;
    setSending(true);
    try { await api.sendSms(result.ref_code, phone.trim()); setSmsMessage(t.smsQueued); }
    catch (err) { setSmsMessage(errorStatus(err) === 422 && err instanceof Error ? err.message : t.smsFailed); }
    finally { setSending(false); }
  };

  return (
    <Shell>
      {result.urgent ? (
        <UrgentCard reasons={result.urgent_reasons} redFlags={result.red_flags} />
      ) : (
        <>
          <div className="grid gap-6 md:grid-cols-[.8fr_1.2fr]">
            <section className="rounded-3xl border border-rose-100 bg-white p-6 text-center shadow-sm">
              <LevelBadge level={result.level} label={t.levelNames[result.level]} />
              <Gauge probability={result.probability ?? 0} color={levelColor[result.level]} caption={t.estimated} />
            </section>
            <section className="rounded-3xl border border-rose-100 bg-white p-6 shadow-sm">
              <h2 className="text-xl font-bold text-[#442836]">{t.influenced}</h2>
              <FactorChart factors={result.top_factors} emptyText={t.noFactors} hint={t.factorHint} strengthText={t.strength} />
            </section>
          </div>
          <p className="mt-6 rounded-2xl border border-rose-100 bg-white p-5 text-lg leading-7 text-slate-700">{advice}</p>
        </>
      )}

      <section className="mt-6 rounded-3xl bg-plum p-6 text-center text-white">
        <p className="text-sm font-semibold opacity-80">{t.refCode}</p>
        <div className="mt-2 flex flex-wrap items-center justify-center gap-3">
          <strong className="font-mono text-4xl tracking-[0.12em]">{result.ref_code}</strong>
          <button type="button" onClick={copy} className="rounded-full bg-white/15 px-4 py-2 text-sm font-bold hover:bg-white/25" aria-live="polite">{copied ? t.copied : t.copy}</button>
        </div>
        <p className="mt-3 text-sm">{t.showCode}</p>
        <p className="mt-1 text-xs opacity-70">{t.created}: {new Date(result.created_at).toLocaleString(language === "sw" ? "sw-KE" : "en-KE")}</p>
      </section>

      {smsEnabled && (
        <section className="mt-6 rounded-2xl border border-rose-100 bg-white p-5">
          <h2 className="font-bold text-[#442836]">{t.smsTitle}</h2>
          <div className="mt-4 flex flex-col gap-3 sm:flex-row">
            <input type="tel" inputMode="tel" autoComplete="tel" value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="07XX XXX XXX" aria-label={t.smsTitle} className="min-w-0 flex-1 rounded-xl border border-slate-300 px-4 py-3" />
            <button type="button" onClick={sendSms} disabled={!consent || !phone.trim() || sending} className="rounded-xl bg-plum px-5 py-3 font-bold text-white disabled:opacity-50">{t.smsSend}</button>
          </div>
          <label className="mt-3 flex gap-2 text-sm text-slate-600"><input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />{t.smsConsent}</label>
          {smsMessage && <p className="mt-3 text-sm font-semibold" role="status">{smsMessage}</p>}
        </section>
      )}

      <div className="mt-6 flex justify-center">
        <a href={api.reportUrl(result.ref_code)} target="_blank" rel="noopener noreferrer" className="rounded-full border-2 border-plum bg-white px-6 py-3 font-bold text-plum hover:bg-rose-50">{t.download}</a>
      </div>
      <div className="mt-8 flex justify-center">
        <DeleteSection result={result} onDeleted={() => setState({ kind: "deleted" })} />
      </div>
      <p className="mt-10 text-center text-sm text-slate-500">{t.disclaimer}</p>
    </Shell>
  );
}

export default function ResultPage() {
  return <Suspense fallback={<main className="min-h-screen p-10 text-center">…</main>}><ResultContent /></Suspense>;
}
