import type { DashboardOverview } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  data: DashboardOverview;
  onSelectVisitForCall: (visitId: number) => void;
}

function toLocalIsoDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function formatDispatchHeading(scheduledDate?: string): { heading: string; phrase: string } {
  const cleaned = scheduledDate?.trim();
  if (!cleaned) {
    return { heading: 'Dispatch Schedule', phrase: 'upcoming' };
  }

  const now = new Date();
  const todayIso = toLocalIsoDate(now);
  const tomorrow = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
  const tomorrowIso = toLocalIsoDate(tomorrow);

  if (cleaned === todayIso) {
    return { heading: "Today's Dispatch", phrase: "today's" };
  }
  if (cleaned === tomorrowIso) {
    return { heading: "Tomorrow's Dispatch", phrase: "tomorrow's" };
  }

  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(cleaned);
  if (match) {
    const localDate = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
    if (!Number.isNaN(localDate.getTime())) {
      const formatted = localDate.toLocaleDateString(undefined, {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      });
      return { heading: `Dispatch — ${formatted}`, phrase: `the ${formatted}` };
    }
  }
  return { heading: 'Dispatch Schedule', phrase: 'upcoming' };
}

export function OperationsOverview({ data, onSelectVisitForCall }: Props) {
  const { summary, visits, scheduled_date } = data;
  const { heading, phrase } = formatDispatchHeading(scheduled_date);

  const ledger = [
    {
      label: 'Scheduled Visits',
      value: summary.total_visits,
      color: 'text-[#252B27]',
    },
    {
      label: 'Confirmed',
      value: summary.confirmed_or_scheduled,
      color: 'text-[#24483F]',
    },
    {
      label: 'Awaiting Confirmation',
      value: summary.pending,
      color: 'text-[#805B10]',
    },
    {
      label: 'Waiting Customers',
      value: summary.waiting_list_count,
      color: 'text-[#252B27]',
    },
    {
      label: 'Needs Attention',
      value: summary.escalated_or_attention,
      color: summary.escalated_or_attention > 0 ? 'text-[#C65D3A]' : 'text-[#252B27]',
    },
  ];

  return (
    <div className="space-y-8">
      <div className="border-b border-[#DCD4C6] pb-6">
        <h1 className="text-3xl font-normal tracking-tight text-[#252B27]">
          {heading}
        </h1>
        <p className="text-base text-[#58605B] mt-2 max-w-3xl">
          Shramii confirms {phrase} home appliance repair visits, gathers missing details in
          English or Hindi, and routes urgent or unclear cases to your team.
        </p>
      </div>

      <div className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 divide-y sm:divide-y-0 sm:divide-x divide-[#DCD4C6]">
        {ledger.map((item) => (
          <div key={item.label} className="px-6 py-5">
            <div className="text-sm font-medium text-[#58605B]">{item.label}</div>
            <div className={`mt-2 text-4xl font-editorial font-normal ${item.color}`}>
              {item.value}
            </div>
          </div>
        ))}
      </div>

      <section className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-[#DCD4C6] bg-[#EFE9DC]/60 flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h2 className="text-xl font-normal text-[#252B27]">
              Service Schedule for {scheduled_date}
            </h2>
            <p className="text-sm text-[#58605B] mt-0.5">
              {visits.length} visits across {summary.available_technicians} technicians
            </p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-base">
            <thead>
              <tr className="border-b border-[#DCD4C6] bg-[#F5F1E8]/70 text-sm text-[#58605B]">
                <th className="py-3.5 px-5 font-semibold">Customer</th>
                <th className="py-3.5 px-4 font-semibold">Appliance &amp; Issue</th>
                <th className="py-3.5 px-4 font-semibold">Landmark</th>
                <th className="py-3.5 px-4 font-semibold">Appointment Time</th>
                <th className="py-3.5 px-4 font-semibold">Technician</th>
                <th className="py-3.5 px-4 font-semibold">Status</th>
                <th className="py-3.5 px-5 font-semibold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E6DFD3]">
              {visits.map((v) => (
                <tr key={v.visit_id} className="hover:bg-[#F5F1E8]/60">
                  <td className="py-4 px-5 font-medium text-[#252B27] whitespace-nowrap">
                    {v.customer_name}
                    {v.is_from_waitlist && (
                      <span className="ml-2 px-2 py-0.5 text-xs bg-[#FBF5E6] text-[#805B10] border border-[#E8D29B] rounded-sm">
                        Waitlist
                      </span>
                    )}
                  </td>
                  <td className="py-4 px-4 text-[#252B27]">
                    <div className="font-medium">{v.appliance_type}</div>
                    <div className="text-sm text-[#58605B]">
                      {v.issue_description || 'No issue recorded'}
                    </div>
                  </td>
                  <td className="py-4 px-4 text-[#58605B]">{v.landmark || '—'}</td>
                  <td className="py-4 px-4 font-mono text-sm text-[#252B27] whitespace-nowrap">
                    {v.service_window}
                  </td>
                  <td className="py-4 px-4 text-[#252B27] whitespace-nowrap">
                    {v.assigned_technician_name}
                  </td>
                  <td className="py-4 px-4 whitespace-nowrap">
                    <StatusBadge status={v.status} />
                  </td>
                  <td className="py-4 px-5 text-right whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => onSelectVisitForCall(v.visit_id)}
                      className="px-3.5 py-1.5 text-sm font-medium border border-[#24483F] text-[#24483F] rounded-sm bg-transparent hover:bg-[#24483F] hover:text-white transition-colors cursor-pointer"
                    >
                      Simulate Call
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
