import type { DashboardOverview } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  data: DashboardOverview;
  onSelectVisitForCall: (visitId: number) => void;
}

export function OperationsOverview({ data, onSelectVisitForCall }: Props) {
  const { summary, visits, scheduled_date } = data;

  const cards = [
    {
      label: 'Total Scheduled Visits',
      value: summary.total_visits,
      tone: 'text-[#1B2330]',
    },
    {
      label: 'Confirmed Visits',
      value: summary.confirmed_or_scheduled,
      tone: 'text-emerald-800',
    },
    {
      label: 'Pending Visits',
      value: summary.pending,
      tone: 'text-amber-800',
    },
    {
      label: 'Waiting Customers',
      value: summary.waiting_list_count,
      tone: 'text-[#1B2330]',
    },
    {
      label: 'Human Attention Required',
      value: summary.escalated_or_attention,
      tone: summary.escalated_or_attention > 0 ? 'text-red-800' : 'text-[#1B2330]',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="bg-white border border-[#E5E2DC] rounded-md px-5 py-4">
        <h2 className="text-base font-semibold text-[#1B2330]">
          How Shramii Dispatch Works
        </h2>
        <p className="text-sm text-[#4A5568] mt-1">
          This dispatch board tracks tomorrow&apos;s home appliance repair visits. It automatically
          confirms appointments, collects missing details in English or Hindi, fills cancellations
          from the waiting list, and flags urgent or unclear cases for a human dispatcher.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {cards.map((card) => (
          <div
            key={card.label}
            className="bg-white border border-[#E5E2DC] rounded-md p-5 flex flex-col justify-between min-h-[104px]"
          >
            <div className="text-sm font-medium text-[#5A6577]">{card.label}</div>
            <div className={`mt-2 text-3xl font-semibold font-mono ${card.tone}`}>
              {card.value}
            </div>
          </div>
        ))}
      </div>

      <div className="bg-white border border-[#E5E2DC] rounded-md overflow-hidden">
        <div className="px-5 py-4 border-b border-[#E5E2DC] flex flex-wrap items-center justify-between gap-3 bg-[#FAF9F6]">
          <div>
            <h2 className="text-base font-semibold text-[#1B2330]">
              Tomorrow&apos;s Service Visits ({scheduled_date})
            </h2>
            <p className="text-sm text-[#5A6577] mt-0.5">
              Appointments across {summary.available_technicians} available field technicians.
            </p>
          </div>
          <span className="text-sm font-mono text-[#5A6577]">
            {visits.length} visits
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="border-b border-[#E5E2DC] bg-[#FAF9F6] text-xs uppercase tracking-wider text-[#5A6577]">
                <th className="py-3 px-4 font-semibold">Customer</th>
                <th className="py-3 px-4 font-semibold">Appliance</th>
                <th className="py-3 px-4 font-semibold">Reported Issue</th>
                <th className="py-3 px-4 font-semibold">Landmark</th>
                <th className="py-3 px-4 font-semibold">Service Window</th>
                <th className="py-3 px-4 font-semibold">Technician</th>
                <th className="py-3 px-4 font-semibold">Status</th>
                <th className="py-3 px-4 font-semibold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ECEAE4]">
              {visits.map((v) => (
                <tr key={v.visit_id} className="hover:bg-[#FAF9F6]">
                  <td className="py-3.5 px-4 font-medium text-[#1B2330] whitespace-nowrap">
                    {v.customer_name}
                    {v.is_from_waitlist && (
                      <span className="ml-2 px-1.5 py-0.5 text-xs bg-amber-100 text-amber-900 rounded">
                        Waitlist
                      </span>
                    )}
                  </td>
                  <td className="py-3.5 px-4 text-[#1B2330] whitespace-nowrap">
                    {v.appliance_type}
                  </td>
                  <td className="py-3.5 px-4 text-[#444E5E] max-w-xs">
                    {v.issue_description || '—'}
                  </td>
                  <td className="py-3.5 px-4 text-[#5A6577]">{v.landmark || '—'}</td>
                  <td className="py-3.5 px-4 font-mono text-sm text-[#1B2330] whitespace-nowrap">
                    {v.service_window}
                  </td>
                  <td className="py-3.5 px-4 text-[#1B2330] whitespace-nowrap">
                    {v.assigned_technician_name}
                  </td>
                  <td className="py-3.5 px-4 whitespace-nowrap">
                    <StatusBadge status={v.status} />
                  </td>
                  <td className="py-3.5 px-4 text-right whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => onSelectVisitForCall(v.visit_id)}
                      className="px-3 py-1.5 text-sm font-medium border border-[#D4CFC7] rounded bg-white hover:bg-[#F2EFE9] text-[#1B2330] cursor-pointer"
                    >
                      Simulate Call
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
