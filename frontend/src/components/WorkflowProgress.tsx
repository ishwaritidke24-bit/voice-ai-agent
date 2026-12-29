import { useEffect, useState } from 'react';

const STEPS = [
  '1. Contacting customer',
  '2. Understanding the repair request',
  '3. Checking technician availability',
  '4. Confirming the appointment or requesting human help',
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
    }, 850);
    return () => window.clearInterval(timer);
  }, [active]);

  if (!active) return null;

  return (
    <div className="bg-[#FBF5E6] border border-[#D5A441] rounded-sm p-5 space-y-3">
      <div className="text-base font-semibold text-[#252B27]">
        Processing customer request...
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {STEPS.map((label, idx) => {
          const done = idx < stepIdx;
          const current = idx === stepIdx;
          return (
            <div
              key={label}
              className={`px-3.5 py-2.5 rounded-sm border text-sm ${
                current
                  ? 'bg-[#FBF9F4] border-[#24483F] font-semibold text-[#252B27]'
                  : done
                    ? 'bg-[#EBF2EF] border-[#B8CFC6] text-[#24483F]'
                    : 'bg-[#F5F1E8] border-[#DCD4C6] text-[#58605B]'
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
