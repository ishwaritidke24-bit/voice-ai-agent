import type { DashboardOverview } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  data: DashboardOverview;
  onSelectVisitForCall: (visitId: number) => void;
}

export function OperationsOverview({ data, onSelectVisitForCall }: Props) {
  const { summary, visits, scheduled_date } = data;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
        <div className="bg-white border border-[#E5E2DC] rounded-md p-3">
          <div className="text-[11px] uppercase tracking-wider text-[#5A6577] font-semibold">
            Scheduled Visits
          </div>
          <div className="mt-1 text-2xl font-semibold text-[#1B2330] font-mono">
            {summary.total_visits}
          </div>
        </div>
        <div className="bg-white border border-[#E5E2DC] rounded-md p-3">
          <div className="text-[11px] uppercase tracking-wider text-[#5A6577] font-semibold">
            Technicians
          </div>
          <div className="mt-1 text-2xl font-semibold text-[#1B2330] font-mono">
            {summary.available_technicians}
          </div>
        </div>
        <div className="bg-white border border-[#E5E2DC] rounded-md p-3">
          <div className="text-[11px] uppercase tracking-wider text-[#5A6577] font-semibold">
            Waiting List
          </div>
          <div className="mt-1 text-2xl font-semibold text-[#1B2330] font-mono">
            {summary.waiting_list_count}
          </div>
        </div>
        <div className="bg-white border border-[#E5E2DC] rounded-md p-3">
          <div className="text-[11px] uppercase tracking-wider text-emerald-700 font-semibold">
            Confirmed
          </div>
          <div className="mt-1 text-2xl font-semibold text-emerald-800 font-mono">
            {summary.confirmed_or_scheduled}
          </div>
        </div>
        <div className="bg-white border border-[#E5E2DC] rounded-md p-3">
          <div className="text-[11px] uppercase tracking-wider text-amber-700 font-semibold">
            Pending
          </div>
          <div className="mt-1 text-2xl font-semibold text-amber-800 font-mono">
            {summary.pending}
          </div>
        </div>
        <div className="bg-white border border-[#E5E2DC] rounded-md p-3">
          <div className="text-[11px] uppercase tracking-wider text-[#5A6577] font-semibold">
            Cancelled
          </div>
          <div className="mt-1 text-2xl font-semibold text-[#1B2330] font-mono">
            {summary.cancelled}
          </div>
        </div>
        <div className="bg-white border border-[#E5E2DC] rounded-md p-3">
          <div className="text-[11px] uppercase tracking-wider text-red-700 font-semibold">
            Human Attention
          </div>
          <div className="mt-1 text-2xl font-semibold text-red-800 font-mono">
            {summary.escalated_or_attention}
          </div>
        </div>
      </div>

      <div className="bg-white border border-[#E5E2DC] rounded-md overflow-hidden">
        <div className="px-4 py-3 border-b border-[#E5E2DC] flex flex-wrap items-center justify-between gap-2 bg-[#FAF9F6]">
          <div>
            <h2 className="text-sm font-semibold text-[#1B2330]">
              Tomorrow&apos;s Service Visits ({scheduled_date})
            </h2>
            <p className="text-xs text-[#5A6577]">
              Customer confirmation queue across 3 active field technicians.
            </p>
          </div>
          <span className="text-xs font-mono text-[#5A6577]">
            {visits.length} total records
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="border-b border-[#E5E2DC] bg-[#FAF9F6] text-[11px] uppercase tracking-wider text-[#5A6577]">
                <th className="py-2.5 px-3 font-semibold">Visit</th>
                <th className="py-2.5 px-3 font-semibold">Customer</th>
                <th className="py-2.5 px-3 font-semibold">Appliance</th>
                <th className="py-2.5 px-3 font-semibold">Repair Issue</th>
                <th className="py-2.5 px-3 font-semibold">Landmark</th>
                <th className="py-2.5 px-3 font-semibold">Service Window</th>
                <th className="py-2.5 px-3 font-semibold">Assigned Technician</th>
                <th className="py-2.5 px-3 font-semibold">Status</th>
                <th className="py-2.5 px-3 font-semibold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ECEAE4]">
              {visits.map((v) => (
                <tr key={v.visit_id} className="hover:bg-[#FAF9F6]">
                  <td className="py-2.5 px-3 font-mono text-xs text-[#5A6577]">
                    #{v.visit_id}
                    {v.is_from_waitlist && (
                      <span className="ml-1.5 px-1.5 py-0.5 text-[10px] bg-amber-100 text-amber-900 rounded">
                        WL
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 px-3 font-medium text-[#1B2330]">
                    {v.customer_name}
                  </td>
                  <td className="py-2.5 px-3 text-[#1B2330]">{v.appliance_type}</td>
                  <td className="py-2.5 px-3 text-[#444E5E] max-w-xs">
                    {v.issue_description}
                  </td>
                  <td className="py-2.5 px-3 text-[#5A6577]">{v.landmark}</td>
                  <td className="py-2.5 px-3 font-mono text-xs text-[#1B2330]">
                    {v.service_window}
                  </td>
                  <td className="py-2.5 px-3 text-[#1B2330]">
                    {v.assigned_technician_name}
                  </td>
                  <td className="py-2.5 px-3">
                    <StatusBadge status={v.status} />
                  </td>
                  <td className="py-2.5 px-3 text-right">
                    <button
                      type="button"
                      onClick={() => onSelectVisitForCall(v.visit_id)}
                      className="px-2.5 py-1 text-xs font-medium border border-[#D4CFC7] rounded bg-white hover:bg-[#F2EFE9] text-[#1B2330] cursor-pointer"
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
