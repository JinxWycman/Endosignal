import { Level } from "../lib/types";

const styles: Record<Level, string> = {
  low: "bg-emerald-50 text-emerald-800 border-emerald-200",
  moderate: "bg-amber-50 text-amber-800 border-amber-200",
  high: "bg-rose-100 text-rose-800 border-rose-300",
  urgent: "bg-red-700 text-white border-red-800",
};

export const levelColor: Record<Level, string> = {
  low: "#047857",
  moderate: "#b45309",
  high: "#be123c",
  urgent: "#b91c1c",
};

export default function LevelBadge({ level, label }: { level: Level; label?: string }) {
  return (
    <span className={`inline-flex items-center rounded-full border px-3 py-1 text-sm font-bold capitalize ${styles[level]}`}>
      {label ?? level}
    </span>
  );
}
