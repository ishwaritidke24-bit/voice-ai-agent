import type { EscalationItem } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  escalations: EscalationItem[];
}

export function EscalationQueue({ escalations }: Props) {
  return (
    <div className="bg-white border border-[#E5E2DC] rounded-md overflow-hidden">
      <div className="px-4 py-3 border-b border-[#E5E2DC] bg-[#FAF9F6] flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-[#1B2330]">
            Human Escalation Queue
          </h2>
          <p className="text-xs text-[#5A6577]">
            Ambiguous time preferences, urgent safety hazards, full slots, and unsupported repair cost queries awaiting dispatcher review.
          </p>
        </div>
        <span className="font-mono text-xs text-[#5A6577]">
          {escalations.length} open
        </span>
      </div>

      {escalations.length === 0 ? (
        <div className="p-8 text-center text-xs text-[#5A6577]">
          No human escalations triggered in this session yet. Run Scenario 3, 4, 5, 6, or 7 (or simulate a safety/ambiguous call) to populate this queue.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="border-b border-[#E5E2DC] bg-[#FAF9F6] text-[11px] uppercase tracking-wider text-[#5A6577]">
                <th className="py-2.5 px-3 font-semibold">Visit</th>
                <th className="py-2.5 px-3 font-semibold">Customer</th>
                <th className="py-2.5 px-3 font-semibold">Urgency</th>
                <th className="py-2.5 px-3 font-semibold">Reason for Escalation</th>
                <th className="py-2.5 px-3 font-semibold">Original Response</th>
                <th className="py-2.5 px-3 font-semibold">Workflow Stage</th>
                <th className="py-2.5 px-3 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ECEAE4] text-xs">
              {escalations.map((e) => (
                <tr key={e.visit_id} className="hover:bg-[#FAF9F6]">
                  <td className="py-2.5 px-3 font-mono text-[#5A6577]">#{e.visit_id}</td>
                  <td className="py-2.5 px-3 font-medium text-[#1B2330]">
                    {e.customer_name}
                  </td>
                  <td className="py-2.5 px-3">
                    <StatusBadge status={e.urgency} />
                  </td>
                  <td className="py-2.5 px-3 text-[#1B2330] max-w-sm">{e.reason}</td>
                  <td className="py-2.5 px-3 text-[#5A6577] max-w-xs">
                    {e.original_response}
                  </td>
                  <td className="py-2.5 px-3 font-mono text-[#5A6577]">
                    {e.workflow_stage}
                  </td>
                  <td className="py-2.5 px-3">
                    <StatusBadge status={e.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
