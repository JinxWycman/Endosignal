"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, errorStatus } from "../../lib/api";
import { CLINICIAN_KEY_STORAGE } from "../../components/ClinicianGuard";

export default function ClinicianLoginPage() {
  const router = useRouter();
  const [key, setKey] = useState("");
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    if (sessionStorage.getItem(CLINICIAN_KEY_STORAGE)) router.replace("/clinician/queue");
  }, [router]);

  const login = async (event: React.FormEvent) => {
    event.preventDefault();
    const value = key.trim();
    if (!value) { setError("Enter the clinician key."); return; }
    setChecking(true);
    setError("");
    try {
      await api.getQueue(value); // a cheap call that the backend protects with the key
      sessionStorage.setItem(CLINICIAN_KEY_STORAGE, value);
      router.push("/clinician/queue");
    } catch (err) {
      setError(errorStatus(err) === 401 ? "Invalid clinician key." : err instanceof Error ? err.message : "Unable to verify clinician access.");
      setChecking(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f8f5f7] px-5">
      <form onSubmit={login} className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-7 shadow-xl">
        <Link href="/" className="text-sm font-black tracking-[0.14em] text-plum">ENDOSIGNAL</Link>
        <h1 className="mt-6 text-3xl font-bold text-slate-900">Clinician access</h1>
        <p className="mt-2 text-slate-500">Enter the key provided for this workspace to open the triage queue.</p>
        <label className="mt-6 block text-sm font-bold text-slate-700" htmlFor="clinician-key">Clinician key</label>
        <input id="clinician-key" type="password" autoComplete="current-password" autoFocus value={key} onChange={(event) => setKey(event.target.value)} className="mt-2 h-14 w-full rounded-xl border border-slate-300 px-4 outline-none focus:border-plum" />
        {error && <p className="mt-3 text-sm font-semibold text-red-700" role="alert">{error}</p>}
        <button type="submit" disabled={checking} className="mt-5 h-14 w-full rounded-xl bg-plum font-bold text-white disabled:opacity-60">{checking ? "Checking…" : "Continue"}</button>
        {api.usingMocks && <p className="mt-4 text-center text-xs text-slate-400">Demo mode: any key works.</p>}
      </form>
    </main>
  );
}
