import type { ActivityItem } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  events: ActivityItem[];
}

export function ActivityLog({ events }: Props) {
  return (
    <div className="bg-white border border-[#E5E2DC] rounded-md overflow-hidden">
      <div className="px-5 py-4 border-b border-[#E5E2DC] bg-[#FAF9F6] flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-[#1B2330]">Dispatch Activity Log</h2>
          <p className="text-sm text-[#5A6577] mt-0.5">
            Chronological events recorded from actual workflow executions.
          </p>
        </div>
        <span className="font-mono text-sm text-[#5A6577]">{events.length} events</span>
      </div>

      {events.length === 0 ? (
        <div className="p-10 text-center text-sm text-[#5A6577]">
          No workflow events recorded yet. Run a simulated call or scenario to record activity.
        </div>
      ) : (
        <div className="divide-y divide-[#ECEAE4]">
          {events.map((ev, idx) => (
            <div
              key={`${ev.timestamp}-${ev.event_type}-${idx}`}
              className="px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 text-sm"
            >
              <div className="flex flex-wrap items-center gap-3">
                <StatusBadge status={ev.event_type} />
                <span className="font-mono text-xs text-[#5A6577]">Visit #{ev.visit_id}</span>
                <span className="font-medium text-[#1B2330]">{ev.customer_name}</span>
                <span className="text-[#444E5E]">{ev.summary}</span>
              </div>
              <span className="font-mono text-xs text-[#5A6577]">
                {ev.timestamp ? new Date(ev.timestamp).toLocaleTimeString() : '—'}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
