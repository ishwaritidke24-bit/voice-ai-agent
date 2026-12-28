import type { ActivityItem } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  events: ActivityItem[];
}

export function ActivityLog({ events }: Props) {
  return (
    <div className="bg-white border border-[#E5E2DC] rounded-md overflow-hidden">
      <div className="px-4 py-3 border-b border-[#E5E2DC] bg-[#FAF9F6] flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-[#1B2330]">Dispatch Activity Log</h2>
          <p className="text-xs text-[#5A6577]">
            Chronological workflow events recorded during actual execution. Seeded initial state has no fabricated timestamps.
          </p>
        </div>
        <span className="font-mono text-xs text-[#5A6577]">{events.length} events</span>
      </div>

      {events.length === 0 ? (
        <div className="p-8 text-center text-xs text-[#5A6577]">
          No workflow events recorded yet. Trigger a call or run a scenario to record real execution events.
        </div>
      ) : (
        <div className="divide-y divide-[#ECEAE4]">
          {events.map((ev, idx) => (
            <div
              key={`${ev.timestamp}-${ev.event_type}-${idx}`}
              className="px-4 py-3 flex flex-wrap items-center justify-between gap-2 text-xs"
            >
              <div className="flex items-center gap-2.5">
                <StatusBadge status={ev.event_type} />
                <span className="font-mono text-[#5A6577]">Visit #{ev.visit_id}</span>
                <span className="font-medium text-[#1B2330]">{ev.customer_name}</span>
                <span className="text-[#444E5E]">{ev.summary}</span>
              </div>
              <span className="font-mono text-[11px] text-[#5A6577]">
                {new Date(ev.timestamp).toLocaleTimeString()}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
