"use client";

import { useT } from "../lib/i18n";

// Leaves the site instantly and replaces this page in history (safety feature).
export default function QuickExit() {
  const t = useT();
  return (
    <button
      type="button"
      onClick={() => window.location.replace("https://www.google.com")}
      className="fixed bottom-5 right-5 z-50 rounded-full bg-plum px-5 py-3 text-sm font-bold text-white shadow-lg shadow-plum/20 focus:outline-none focus-visible:ring-4 focus-visible:ring-plum/30"
    >
      {t.quickExit}
    </button>
  );
}
