import { Strength, TopFactor } from "../lib/types";

type Props = {
  factors: TopFactor[];
  emptyText: string;
  hint?: string;
  /** Show the raw log-odds impact (clinician view). */
  showValues?: boolean;
  /** Patient view: plain-language strength per factor, instead of numbers. */
  strengthText?: Record<Strength, string>;
};

// Horizontal bars scaled to the largest impact. Impacts are SHAP log-odds
// contributions, so bars show relative influence, not a percentage.
export default function FactorChart({ factors, emptyText, hint, showValues = false, strengthText }: Props) {
  if (!factors.length) return <p className="mt-4 text-sm text-slate-500">{emptyText}</p>;
  const max = Math.max(...factors.map((factor) => factor.impact), 0.0001);
  return (
    <div className="mt-4">
      <ul className="space-y-4">
        {factors.map((factor) => (
          <li key={factor.feature}>
            <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
              <span className="font-semibold text-[#442836]">{factor.label}</span>
              {showValues && <span className="shrink-0 font-mono text-xs text-slate-500">+{factor.impact.toFixed(3)}</span>}
              {!showValues && strengthText && <span className="shrink-0 text-xs font-semibold text-[#9d4f69]">{strengthText[factor.strength]}</span>}
            </div>
            <div className="h-3 overflow-hidden rounded-full bg-rose-100">
              <div className="h-full rounded-full bg-[#9d4f69]" style={{ width: `${Math.max(6, (factor.impact / max) * 100)}%` }} />
            </div>
          </li>
        ))}
      </ul>
      {hint && <p className="mt-4 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}
