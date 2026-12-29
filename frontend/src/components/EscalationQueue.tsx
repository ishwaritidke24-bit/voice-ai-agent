import type { EscalationItem } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  escalations: EscalationItem[];
}

export function EscalationQueue({ escalations }: Props) {
  return (
    <div className="space-y-8">
      <div className="border-b border-[#DCD4C6] pb-6">
        <h1 className="text-3xl font-normal tracking-tight text-[#252B27]">
          Needs Attention
        </h1>
        <p className="text-base text-[#58605B] mt-2 max-w-3xl">
          Cases where the system did not auto-confirm an appointment—such as safety hazards, unclear time preferences, full slots, or unknown repair costs—so a human dispatcher can step in.
        </p>
      </div>

      {escalations.length === 0 ? (
        <div className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm p-12 text-center text-base text-[#58605B]">
          No cases currently need human attention.
        </div>
      ) : (
        <div className="space-y-4">
          {escalations.map((e) => (
            <article
              key={e.visit_id}
              className={`bg-[#FBF9F4] border rounded-sm p-6 border-l-4 ${
                e.urgency === 'URGENT'
                  ? 'border-[#E7B5A5] border-l-[#C65D3A]'
                  : 'border-[#DCD4C6] border-l-[#D5A441]'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
                <div className="flex items-center gap-3">
                  <h2 className="text-xl font-normal text-[#252B27]">
                    {e.customer_name}
                  </h2>
                  <span className="text-sm font-mono text-[#58605B]">
                    Visit #{e.visit_id}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={e.urgency} />
                  <StatusBadge status={e.status} />
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-base">
                <div>
                  <div className="text-sm font-semibold text-[#58605B]">
                    Why Human Help Is Required
                  </div>
                  <p className="text-[#252B27] mt-1">{e.reason}</p>
                </div>
                <div>
                  <div className="text-sm font-semibold text-[#58605B]">
                    What the Customer Said
                  </div>
                  <p className="text-[#4E5651] mt-1">
                    {e.original_response || 'No spoken message recorded'}
                  </p>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
