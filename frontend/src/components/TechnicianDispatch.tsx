import type { TechnicianLane, WaitingListItem } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  technicians: TechnicianLane[];
  waitingList: WaitingListItem[];
}

export function TechnicianDispatch({ technicians, waitingList }: Props) {
  return (
    <div className="space-y-8">
      <div className="border-b border-[#DCD4C6] pb-6">
        <h1 className="text-3xl font-normal tracking-tight text-[#252B27]">
          Technician Schedule
        </h1>
        <p className="text-base text-[#58605B] mt-2">
          Chronological daily schedule for each field technician, alongside waiting customers eligible for open slots.
        </p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-6">
        <div className="xl:col-span-3 grid grid-cols-1 md:grid-cols-3 gap-6">
          {technicians.map((tech) => {
            const bookedCount = tech.slots.filter((s) => s.occupied).length;
            return (
              <div
                key={tech.technician_id}
                className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm flex flex-col"
              >
                <div className="px-5 py-4 border-b border-[#DCD4C6] bg-[#EFE9DC]/60">
                  <div className="flex items-center justify-between text-sm text-[#58605B]">
                    <span>Technician {tech.technician_id}</span>
                    <span className="font-medium text-[#24483F]">
                      {bookedCount} of {tech.slots.length} booked
                    </span>
                  </div>
                  <h2 className="text-xl font-normal text-[#252B27] mt-1">
                    {tech.name}
                  </h2>
                  <p className="text-sm text-[#58605B]">{tech.specialty}</p>
                </div>

                <div className="p-5 space-y-4 flex-1">
                  {tech.slots.map((slot) => (
                    <div
                      key={slot.time_slot}
                      className={`pl-4 border-l-2 py-1 ${
                        slot.occupied
                          ? 'border-[#24483F]'
                          : 'border-dashed border-[#B8CFC6]'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-sm font-semibold text-[#252B27]">
                          {slot.time_slot}
                        </span>
                        {slot.visit ? (
                          <StatusBadge status={slot.visit.status} />
                        ) : (
                          <span className="text-sm font-medium text-[#24483F]">
                            Available Slot
                          </span>
                        )}
                      </div>

                      {slot.visit ? (
                        <div className="mt-2 space-y-1">
                          <div className="text-base font-medium text-[#252B27]">
                            {slot.visit.customer_name}
                            {slot.visit.is_from_waitlist && (
                              <span className="ml-2 px-2 py-0.5 text-xs bg-[#FBF5E6] text-[#805B10] border border-[#E8D29B] rounded-sm">
                                Waitlist Promoted
                              </span>
                            )}
                          </div>
                          <div className="text-sm text-[#4E5651]">
                            {slot.visit.appliance_type} — {slot.visit.issue_description}
                          </div>
                          <div className="text-sm text-[#58605B]">
                            Near {slot.visit.landmark || 'unspecified landmark'}
                          </div>
                        </div>
                      ) : (
                        <div className="mt-1.5 text-sm text-[#58605B]">
                          Open for rescheduling or waiting-list backfill
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>

        <aside className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm overflow-hidden self-start">
          <div className="px-5 py-4 border-b border-[#DCD4C6] bg-[#EFE9DC]/60">
            <h2 className="text-xl font-normal text-[#252B27]">Waiting Customers</h2>
            <p className="text-sm text-[#58605B] mt-0.5">
              Promoted in priority order when a slot opens
            </p>
          </div>
          <div className="divide-y divide-[#E6DFD3]">
            {waitingList.map((w) => (
              <div key={w.waitlist_id} className="p-4 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-base font-medium text-[#252B27]">
                    {w.priority}. {w.customer_name}
                  </span>
                  <StatusBadge status={w.status} />
                </div>
                <div className="text-sm text-[#4E5651]">{w.issue_description}</div>
                <div className="text-sm text-[#58605B] flex items-center justify-between gap-2 pt-0.5">
                  <span>{w.landmark}</span>
                  <span className="font-mono text-xs">{w.preferred_slot}</span>
                </div>
              </div>
            ))}
          </div>
        </aside>
      </div>
    </div>
  );
}
