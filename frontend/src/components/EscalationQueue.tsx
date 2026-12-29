import type { EscalationItem } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  escalations: EscalationItem[];
}

export function EscalationQueue({ escalations }: Props) {
  return (
    <div className="bg-white border border-[#E5E2DC] rounded-md overflow-hidden">
      <div className="px-5 py-4 border-b border-[#E5E2DC] bg-[#FAF9F6] flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-[#1B2330]">
            Human Escalation Queue
          </h2>
          <p className="text-sm text-[#5A6577] mt-0.5">
            Ambiguous availability, urgent safety hazards, full slots, and unknown repair cost queries awaiting dispatcher review.
          </p>
        </div>
        <span className="font-mono text-sm text-[#5A6577]">
          {escalations.length} open
        </span>
      </div>

      {escalations.length === 0 ? (
        <div className="p-10 text-center text-sm text-[#5A6577]">
          No cases currently require human escalation.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="border-b border-[#E5E2DC] bg-[#FAF9F6] text-xs uppercase tracking-wider text-[#5A6577]">
                <th className="py-3 px-4 font-semibold">Visit</th>
                <th className="py-3 px-4 font-semibold">Customer</th>
                <th className="py-3 px-4 font-semibold">Urgency</th>
                <th className="py-3 px-4 font-semibold">Reason for Escalation</th>
                <th className="py-3 px-4 font-semibold">Original Response</th>
                <th className="py-3 px-4 font-semibold">Stage</th>
                <th className="py-3 px-4 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ECEAE4]">
              {escalations.map((e) => (
                <tr key={e.visit_id} className="hover:bg-[#FAF9F6]">
                  <td className="py-3.5 px-4 font-mono text-[#5A6577]">#{e.visit_id}</td>
                  <td className="py-3.5 px-4 font-medium text-[#1B2330]">
                    {e.customer_name}
                  </td>
                  <td className="py-3.5 px-4">
                    <StatusBadge status={e.urgency} />
                  </td>
                  <td className="py-3.5 px-4 text-[#1B2330] max-w-sm">{e.reason}</td>
                  <td className="py-3.5 px-4 text-[#5A6577] max-w-xs">
                    {e.original_response}
                  </td>
                  <td className="py-3.5 px-4 font-mono text-xs text-[#5A6577]">
                    {e.workflow_stage}
                  </td>
                  <td className="py-3.5 px-4">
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
