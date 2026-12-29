import type { TechnicianLane, WaitingListItem } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  technicians: TechnicianLane[];
  waitingList: WaitingListItem[];
}

export function TechnicianDispatch({ technicians, waitingList }: Props) {
  return (
    <div className="grid grid-cols-1 xl:grid-cols-4 gap-5">
      <div className="xl:col-span-3 grid grid-cols-1 md:grid-cols-3 gap-5">
        {technicians.map((tech) => (
          <div
            key={tech.technician_id}
            className="bg-white border border-[#E5E2DC] rounded-md overflow-hidden flex flex-col"
          >
            <div className="px-4 py-3.5 border-b border-[#E5E2DC] bg-[#FAF9F6]">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono text-[#5A6577]">
                  TECH-{tech.technician_id}
                </span>
                <span className="text-xs text-[#5A6577]">
                  {tech.slots.filter((s) => s.occupied).length}/{tech.slots.length} booked
                </span>
              </div>
              <h3 className="text-base font-semibold text-[#1B2330] mt-0.5">
                {tech.name}
              </h3>
              <p className="text-sm text-[#5A6577]">{tech.specialty}</p>
            </div>

            <div className="p-4 space-y-3 flex-1">
              {tech.slots.map((slot) => (
                <div
                  key={slot.time_slot}
                  className={`border rounded p-3 ${
                    slot.occupied
                      ? 'border-[#D9D5CD] bg-[#FCFBF8]'
                      : 'border-dashed border-emerald-300 bg-emerald-50/40'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-sm font-semibold text-[#1B2330]">
                      {slot.time_slot}
                    </span>
                    {slot.visit ? (
                      <StatusBadge status={slot.visit.status} />
                    ) : (
                      <span className="text-xs font-mono text-emerald-800 font-medium">
                        OPEN SLOT
                      </span>
                    )}
                  </div>

                  {slot.visit ? (
                    <div className="mt-2 text-sm space-y-1">
                      <div className="font-medium text-[#1B2330]">
                        {slot.visit.customer_name}
                        {slot.visit.is_from_waitlist && (
                          <span className="ml-2 px-1.5 py-0.5 text-xs bg-amber-100 text-amber-900 rounded">
                            Waitlist Promoted
                          </span>
                        )}
                      </div>
                      <div className="text-[#444E5E]">
                        {slot.visit.appliance_type} — {slot.visit.issue_description}
                      </div>
                      <div className="text-xs text-[#5A6577]">
                        Landmark: {slot.visit.landmark}
                      </div>
                    </div>
                  ) : (
                    <div className="mt-1.5 text-sm text-[#5A6577]">
                      Available for reschedule or waitlist backfill
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="bg-white border border-[#E5E2DC] rounded-md overflow-hidden">
        <div className="px-4 py-3.5 border-b border-[#E5E2DC] bg-[#FAF9F6]">
          <h3 className="text-base font-semibold text-[#1B2330]">Waiting List</h3>
          <p className="text-sm text-[#5A6577]">
            Priority-ordered customers eligible for cancelled slots
          </p>
        </div>
        <div className="divide-y divide-[#ECEAE4]">
          {waitingList.map((w) => (
            <div key={w.waitlist_id} className="p-4 text-sm space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-[#1B2330]">
                  #{w.priority} · {w.customer_name}
                </span>
                <StatusBadge status={w.status} />
              </div>
              <div className="text-[#444E5E]">{w.issue_description}</div>
              <div className="flex items-center justify-between text-xs text-[#5A6577]">
                <span>{w.landmark}</span>
                <span className="font-mono">Pref: {w.preferred_slot}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
