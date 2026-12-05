"use client";

import { useLanguage } from "../app/providers";
import { useT } from "../lib/i18n";
import { RedFlags } from "../lib/types";

// Shows red-flag reasons. In Kiswahili, reasons come from the flags themselves,
// because the API returns English reason text.
export default function UrgentCard({ reasons, redFlags }: { reasons: string[]; redFlags: Partial<RedFlags> }) {
  const { language } = useLanguage();
  const t = useT();
  const items = language === "sw"
    ? Object.entries(redFlags).filter(([, on]) => on).map(([key]) => t.redFlags[key] || key)
    : reasons;
  return (
    <section className="rounded-3xl border-2 border-red-300 bg-red-50 p-6 md:p-8" role="alert">
      <div className="mb-4 inline-flex h-12 w-12 items-center justify-center rounded-full bg-red-700 text-2xl font-bold text-white" aria-hidden>!</div>
      <h1 className="text-3xl font-bold text-red-900">{t.urgentTitle}</h1>
      {items.length > 0 && (
        <ul className="mt-5 space-y-2 text-lg text-red-900">
          {items.map((reason) => <li key={reason} className="flex gap-2"><span aria-hidden>•</span>{reason}</li>)}
        </ul>
      )}
      <p className="mt-5 text-lg font-medium text-red-950">{t.advice.urgent}</p>
    </section>
  );
}
