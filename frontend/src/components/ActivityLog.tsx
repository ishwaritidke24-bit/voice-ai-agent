import type { ActivityItem } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  events: ActivityItem[];
}

export function ActivityLog({ events }: Props) {
  return (
    <div className="space-y-8">
      <div className="border-b border-[#DCD4C6] pb-6">
        <h1 className="text-3xl font-normal tracking-tight text-[#252B27]">
          Activity
        </h1>
        <p className="text-base text-[#58605B] mt-2">
          Chronological history of customer confirmations, cancellations, waiting-list promotions, and human escalations.
        </p>
      </div>

      <section className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm overflow-hidden">
        {events.length === 0 ? (
          <div className="p-12 text-center text-base text-[#58605B]">
            No activity recorded yet. Process a customer request to see events appear here.
          </div>
        ) : (
          <div className="divide-y divide-[#E6DFD3]">
            {events.map((ev, idx) => (
              <div
                key={`${ev.timestamp}-${ev.event_type}-${idx}`}
                className="px-6 py-4 flex flex-wrap items-center justify-between gap-4 text-base"
              >
                <div className="flex flex-wrap items-center gap-3">
                  <StatusBadge status={ev.event_type} />
                  <span className="font-medium text-[#252B27]">
                    {ev.customer_name}
                  </span>
                  <span className="text-[#4E5651]">{ev.summary}</span>
                </div>
                <span className="font-mono text-sm text-[#58605B]">
                  {ev.timestamp ? new Date(ev.timestamp).toLocaleTimeString() : '—'}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
