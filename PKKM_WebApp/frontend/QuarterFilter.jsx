import React from 'react';

export default function QuarterFilter({value, onChange, label = 'Triwulan'}) {
  function toggle(quarter) {
    if (!quarter) return onChange([]);
    onChange(value.includes(quarter)
      ? value.filter(item => item !== quarter)
      : [...value, quarter].sort());
  }

  return (
    <div role="group" aria-label={label}>
      <div className="font-bold text-slate-700 mb-1">Triwulan <span className="font-normal text-slate-500">(bisa pilih lebih dari satu)</span></div>
      <div className="flex flex-wrap gap-1">
        {['', 'TW1', 'TW2', 'TW3', 'TW4'].map(quarter => {
          const active = quarter ? value.includes(quarter) : !value.length;
          return (
            <button key={quarter} type="button" aria-pressed={active}
              onClick={() => toggle(quarter)}
              className={`rounded-lg border px-2 py-2 font-semibold focus-visible:ring-2 focus-visible:ring-offset-1 ${active
                ? 'bg-[#D71920] border-[#D71920] text-white'
                : 'bg-white border-slate-300 text-slate-700 hover:border-[#D71920]'}`}>
              {quarter || 'Semua'}
            </button>
          );
        })}
      </div>
    </div>
  );
}
