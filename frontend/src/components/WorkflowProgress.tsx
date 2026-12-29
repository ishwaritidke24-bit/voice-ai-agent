import { useEffect, useState } from 'react';

const STEPS = [
  '1. Contacting customer',
  '2. Understanding the repair request',
  '3. Checking technician availability',
  '4. Confirming the visit or requesting human help',
];

interface Props {
  active: boolean;
}

export function WorkflowProgress({ active }: Props) {
  const [stepIdx, setStepIdx] = useState(0);

  useEffect(() => {
    if (!active) {
      setStepIdx(0);
      return;
    }
    const timer = window.setInterval(() => {
      setStepIdx((prev) => (prev < STEPS.length - 1 ? prev + 1 : prev));
    }, 900);
    return () => window.clearInterval(timer);
  }, [active]);

  if (!active) return null;

  return (
    <div className="bg-amber-50 border border-amber-200 rounded-md p-4 space-y-2.5">
      <div className="text-sm font-semibold text-amber-950">
        Processing Appointment Request...
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        {STEPS.map((label, idx) => {
          const done = idx < stepIdx;
          const current = idx === stepIdx;
          return (
            <div
              key={label}
              className={`px-3 py-2 rounded border text-sm ${
                current
                  ? 'bg-white border-amber-400 font-semibold text-[#1B2330]'
                  : done
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                    : 'bg-[#FAF9F6] border-[#E5E2DC] text-[#5A6577]'
              }`}
            >
              {label}
            </div>
          );
        })}
      </div>
    </div>
  );
}
