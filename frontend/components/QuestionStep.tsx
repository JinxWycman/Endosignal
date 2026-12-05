"use client";

import { Question } from "../lib/types";
import { useLanguage } from "../app/providers";
import { useT } from "../lib/i18n";

type Props = {
  question: Question;
  number: number;
  value: number | boolean | undefined;
  onChange: (value: number | boolean) => void;
  invalid?: boolean;
};

export default function QuestionStep({ question, number, value, onChange, invalid = false }: Props) {
  const { language } = useLanguage();
  const t = useT();
  const text = language === "sw" ? question.text_sw : question.text_en;
  const id = `q-${question.key}`;
  const heading = (
    <h2 id={id} className="mb-4 text-lg font-bold leading-snug text-[#442836] sm:text-xl">
      <span className="mr-2 text-plum/60">{number}.</span>{text}
    </h2>
  );
  const ring = invalid ? "ring-2 ring-red-300 ring-offset-2 rounded-2xl" : "";

  if (question.type === "yesno") {
    return (
      <fieldset aria-labelledby={id}>
        {heading}
        <div className={`grid grid-cols-2 gap-3 ${ring}`} role="radiogroup" aria-labelledby={id}>
          {[true, false].map((choice) => {
            const selected = value === choice;
            return (
              <button
                key={String(choice)}
                type="button"
                role="radio"
                aria-checked={selected}
                onClick={() => onChange(choice)}
                className={`h-14 rounded-2xl border-2 text-lg font-bold transition focus:outline-none focus-visible:ring-2 focus-visible:ring-plum ${selected ? "border-plum bg-plum text-white" : "border-rose-200 bg-white text-slate-700 hover:border-plum/60"}`}
              >
                {choice ? t.yes : t.no}
              </button>
            );
          })}
        </div>
      </fieldset>
    );
  }

  if (question.type === "scale") {
    const touched = typeof value === "number";
    const numeric = touched ? (value as number) : Math.round((question.min + question.max) / 2);
    return (
      <div>
        {heading}
        <div className={`rounded-2xl border border-rose-100 bg-rose-soft/60 p-5 ${ring}`}>
          <div className={`mb-3 text-center text-4xl font-bold ${touched ? "text-plum" : "text-slate-300"}`} aria-live="polite">
            {touched ? numeric : "–"}
          </div>
          <input
            aria-labelledby={id}
            type="range"
            min={question.min}
            max={question.max}
            step={1}
            value={numeric}
            onChange={(event) => onChange(Number(event.target.value))}
            onClick={(event) => !touched && onChange(Number((event.target as HTMLInputElement).value))}
            className="w-full accent-[#783c55]"
          />
          <div className="mt-2 flex justify-between text-xs font-semibold text-slate-500">
            <span>{question.min} · {t.noPain}</span>
            <span>{t.worstPain} · {question.max}</span>
          </div>
          {!touched && <p className="mt-2 text-center text-sm text-slate-500">{t.moveSlider}</p>}
        </div>
      </div>
    );
  }

  return (
    <div>
      {heading}
      <input
        aria-labelledby={id}
        type="number"
        inputMode="numeric"
        min={question.min}
        max={question.max}
        value={typeof value === "number" && !Number.isNaN(value) ? value : ""}
        onChange={(event) => onChange(event.target.value === "" ? NaN : Number(event.target.value))}
        className={`h-14 w-full rounded-2xl border-2 bg-white px-5 text-2xl font-bold outline-none focus:border-plum ${invalid ? "border-red-300" : "border-rose-200"}`}
      />
      <p className="mt-2 text-sm text-slate-500">{t.range(question.min, question.max)}</p>
    </div>
  );
}
