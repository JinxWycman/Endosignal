"use client";

import { useLanguage } from "../app/providers";

export default function LanguageToggle() {
  const { language, setLanguage } = useLanguage();
  const option = (code: "en" | "sw", label: string, name: string) => (
    <button
      type="button"
      onClick={() => setLanguage(code)}
      aria-pressed={language === code}
      aria-label={name}
      className={`rounded-full px-3 py-1 font-semibold transition ${language === code ? "bg-plum text-white" : "text-plum hover:bg-rose-50"}`}
    >
      {label}
    </button>
  );
  return (
    <div className="flex rounded-full border border-rose-200 bg-white p-1 text-sm" role="group" aria-label="Language / Lugha">
      {option("en", "EN", "English")}
      {option("sw", "SW", "Kiswahili")}
    </div>
  );
}
