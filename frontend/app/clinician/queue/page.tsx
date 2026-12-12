"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, errorStatus } from "../../../lib/api";
import { AssessmentResult, ClinicianStatus } from "../../../lib/types";
import ClinicianGuard, { ClinicianHeader, getClinicianKey, signOut } from "../../../components/ClinicianGuard";
import LevelBadge from "../../../components/LevelBadge";
import { compactRef } from "../../../lib/ref";

const REFRESH_MS = 15000;
const TABS = ["all", "new", "reviewed", "referred"] as const;
type Tab = (typeof TABS)[number];

function timeAgo(value: string) {
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

function QueueContent() {
  const router = useRouter();
  const [items, setItems] = useState<AssessmentResult[] | null>(null);
  const [filter, setFilter] = useState<Tab>("all");
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);

  const load = useCallback(async () => {
    const key = getClinicianKey();
    if (!key) return;
    try {
      // The backend already orders the queue: urgent, then probability, then newest.
      setItems(await api.getQueue(key));
      setUpdatedAt(new Date());
      setError("");
    } catch (err) {
      if (errorStatus(err) === 401) signOut(router);
      else setError(err instanceof Error ? err.message : "Unable to refresh queue.");
    }
  }, [router]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- initial fetch, then poll
    load();
    const timer = window.setInterval(load, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [load]);

  const all = useMemo(() => items ?? [], [items]);
  const counts = useMemo(() => {
    const byStatus: Record<Tab, number> = { all: all.length, new: 0, reviewed: 0, referred: 0 };
    all.forEach((item) => { byStatus[item.status as ClinicianStatus] += 1; });
    return byStatus;
  }, [all]);
  const visible = useMemo(() => {
    const term = compactRef(search);
    return all.filter((item) => (filter === "all" || item.status === filter) && compactRef(item.ref_code).includes(term));
  }, [all, filter, search]);

  const stats: [string, number, string][] = [
    ["Urgent, not yet reviewed", all.filter((i) => i.urgent && i.status === "new").length, "text-red-700"],
    ["High, not yet reviewed", all.filter((i) => i.level === "high" && i.status === "new").length, "text-rose-700"],
    ["Awaiting review", counts.new, "text-plum"],
  ];

  return (
    <ClinicianGuard>
      <div className="min-h-screen bg-[#f8f5f7]">
        <ClinicianHeader />
        <main className="mx-auto max-w-7xl px-5 py-8">
          <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div>
              <p className="text-sm font-bold text-plum">Triage dashboard</p>
              <h1 className="mt-1 text-3xl font-bold text-slate-900">Assessment queue</h1>
              <p className="mt-1 text-xs text-slate-500">
                Urgent first, then highest probability, then newest.
                {updatedAt && <> Updated {updatedAt.toLocaleTimeString()}.</>}{" "}
                <button type="button" onClick={load} className="font-bold text-plum hover:underline">Refresh</button>
              </p>
            </div>
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search ref code (e.g. ES-7KQ2-M4HD)" aria-label="Search reference code" className="h-11 w-full rounded-xl border border-slate-300 bg-white px-4 md:w-72" />
          </div>

          <div className="mt-6 grid gap-3 sm:grid-cols-3">
            {stats.map(([label, count, color]) => (
              <div key={label} className="rounded-2xl border border-slate-200 bg-white p-4">
                <p className="text-sm text-slate-500">{label}</p>
                <p className={`mt-1 text-3xl font-bold ${color}`}>{items ? count : "–"}</p>
              </div>
            ))}
          </div>

          <div className="mt-5 flex flex-wrap gap-2" role="tablist" aria-label="Filter by status">
            {TABS.map((tab) => (
              <button key={tab} type="button" role="tab" aria-selected={filter === tab} onClick={() => setFilter(tab)} className={`rounded-full px-4 py-2 text-sm font-bold capitalize ${filter === tab ? "bg-plum text-white" : "border border-slate-200 bg-white text-slate-600 hover:border-plum/40"}`}>
                {tab} <span className={filter === tab ? "opacity-80" : "text-slate-400"}>{counts[tab]}</span>
              </button>
            ))}
          </div>

          {error && <p className="mt-4 rounded-xl bg-red-50 px-4 py-3 text-sm font-semibold text-red-700" role="alert">{error}</p>}

          <div className="mt-4 overflow-x-auto rounded-2xl border border-slate-200 bg-white">
            <table className="w-full min-w-[850px] text-left">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr><th className="p-4">Reference</th><th>Channel</th><th>Received</th><th>Level</th><th>Probability</th><th>Top factor</th><th>Status</th></tr>
              </thead>
              <tbody>
                {visible.map((item) => (
                  <tr key={item.ref_code} onClick={() => router.push(`/clinician/${item.ref_code}`)} className={`cursor-pointer border-b border-slate-100 last:border-0 hover:bg-rose-50 ${item.urgent ? "bg-red-50/70" : ""}`}>
                    <td className="p-4"><Link href={`/clinician/${item.ref_code}`} onClick={(event) => event.stopPropagation()} className="font-mono font-bold text-plum hover:underline">{item.ref_code}</Link></td>
                    <td><span className="rounded-full bg-slate-100 px-2 py-1 text-xs font-bold">{item.channel === "web" ? "Web" : "USSD"}</span></td>
                    <td className="text-sm text-slate-500" title={new Date(item.created_at).toLocaleString()}>{timeAgo(item.created_at)}</td>
                    <td><LevelBadge level={item.level} /></td>
                    <td className="font-bold">{item.probability === null ? "—" : `${Math.round(item.probability * 100)}%`}</td>
                    <td className="max-w-56 truncate pr-4 text-sm text-slate-600">{item.urgent ? <span className="font-semibold text-red-700">Red flag</span> : item.top_factors[0]?.label || "—"}</td>
                    <td className="pr-4 text-sm capitalize">{item.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {items === null && !error && <p className="p-8 text-center text-slate-500">Loading queue…</p>}
            {items !== null && visible.length === 0 && <p className="p-8 text-center text-slate-500">No assessments match this filter.</p>}
          </div>
        </main>
      </div>
    </ClinicianGuard>
  );
}

export default function QueuePage() {
  return <Suspense fallback={<main className="min-h-screen p-10 text-center">Loading queue…</main>}><QueueContent /></Suspense>;
}
