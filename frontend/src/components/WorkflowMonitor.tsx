import type { ScenarioMeta, WorkflowRunRecord } from '../types';
import { StatusBadge } from './StatusBadge';

interface Props {
  runs: WorkflowRunRecord[];
  scenarios: ScenarioMeta[];
  runningScenario: string | null;
  onRunScenario: (key: string) => void;
}

export function WorkflowMonitor({
  runs,
  scenarios,
  runningScenario,
  onRunScenario,
}: Props) {
  const latest = runs[0] ?? null;
  const r = latest?.result ?? null;
  const steps = r?.agent_steps ?? [];

  const stageDone = (name: string) => steps.includes(name);

  return (
    <div className="space-y-5">
      <div className="bg-white border border-[#E5E2DC] rounded-md p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div>
            <h2 className="text-sm font-semibold text-[#1B2330]">
              LangGraph Pipeline &amp; Conditional Routing
            </h2>
            <p className="text-xs text-[#5A6577]">
              Run any assignment scenario to execute the compiled StateGraph and inspect live stage outputs.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 mb-4">
          {[
            {
              key: 'calling_agent',
              title: '1. Calling Agent',
              desc: 'IVR 1/2/3, invalid key retries, NO_ANSWER, DNC opt-out, contradiction check',
            },
            {
              key: 'detail_agent',
              title: '2. Detail Agent',
              desc: 'EN/HI/Hinglish extraction, ambiguous slot guard, RAG price & safety check',
            },
            {
              key: 'decision_agent',
              title: '3. Decision Agent',
              desc: '3-tech capacity check, double-booking lock, cancellation waitlist backfill',
            },
            {
              key: 'final_outcome',
              title: '4. Final Outcome',
              desc: r
                ? `${r.workflow_status} · ${r.booking_status}`
                : 'Awaiting workflow execution',
            },
          ].map((stage) => {
            const active =
              stage.key === 'final_outcome' ? Boolean(r) : stageDone(stage.key);
            return (
              <div
                key={stage.key}
                className={`border rounded p-3 ${
                  active
                    ? 'border-emerald-300 bg-emerald-50/40'
                    : 'border-[#E5E2DC] bg-[#FAF9F6]'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#1B2330]">
                    {stage.title}
                  </span>
                  <span
                    className={`text-[10px] font-mono px-1.5 py-0.5 rounded ${
                      active
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-stone-200 text-stone-600'
                    }`}
                  >
                    {active ? 'EXECUTED' : 'IDLE'}
                  </span>
                </div>
                <p className="text-xs text-[#5A6577] mt-1">{stage.desc}</p>
              </div>
            );
          })}
        </div>

        <div className="text-xs text-[#5A6577] border-t border-[#ECEAE4] pt-3 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
          <div>
            <strong className="text-[#1B2330]">No Answer / DNC:</strong> Calling → End
          </div>
          <div>
            <strong className="text-[#1B2330]">Cancellation:</strong> Calling → Decision → Backfill
          </div>
          <div>
            <strong className="text-[#1B2330]">Confirm / Reschedule:</strong> Calling → Detail → Decision
          </div>
          <div>
            <strong className="text-[#1B2330]">Urgent / Ambiguous:</strong> Detail → Human Handoff
          </div>
        </div>
      </div>

      <div className="bg-white border border-[#E5E2DC] rounded-md p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-[#5A6577] mb-2.5">
          Execute Assignment Scenarios via LangGraph
        </h3>
        <div className="flex flex-wrap gap-2">
          {scenarios.map((s) => (
            <button
              key={s.key}
              type="button"
              disabled={runningScenario !== null}
              onClick={() => onRunScenario(s.key)}
              className="px-3 py-1.5 text-xs font-medium border border-[#D4CFC7] rounded bg-[#FAF9F6] hover:bg-[#EFECE6] text-[#1B2330] disabled:opacity-50 cursor-pointer"
            >
              {runningScenario === s.key ? 'Running...' : `[${s.key}] ${s.title}`}
            </button>
          ))}
        </div>
      </div>

      {latest && r ? (
        <div className="bg-white border border-[#E5E2DC] rounded-md p-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ECEAE4] pb-3">
            <div>
              <h3 className="text-sm font-semibold text-[#1B2330]">
                Latest Execution — Visit #{r.visit_id} (Customer #{r.customer_id})
              </h3>
              <div className="text-xs font-mono text-[#5A6577] mt-0.5">
                Path: {r.agent_steps.join(' -> ')}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge status={r.workflow_status} />
              <StatusBadge status={r.booking_status} />
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 text-xs">
            <div className="border border-[#E5E2DC] rounded p-3 bg-[#FAF9F6] space-y-1.5">
              <div className="font-semibold text-[#1B2330]">Input &amp; Calling Output</div>
              <div>
                <span className="text-[#5A6577]">DTMF:</span>{' '}
                <span className="font-mono">
                  {latest.dtmf_inputs.length ? latest.dtmf_inputs.join(', ') : 'None'}
                </span>
              </div>
              <div>
                <span className="text-[#5A6577]">Utterances:</span>{' '}
                {latest.customer_utterances.length
                  ? latest.customer_utterances.join(' | ')
                  : 'None'}
              </div>
              <div>
                <span className="text-[#5A6577]">Call Outcome:</span>{' '}
                <span className="font-mono">{r.call_outcome}</span>
              </div>
              {r.calling_result && (
                <div className="text-[#444E5E] pt-1">{r.calling_result.reason}</div>
              )}
            </div>

            <div className="border border-[#E5E2DC] rounded p-3 bg-[#FAF9F6] space-y-1.5">
              <div className="font-semibold text-[#1B2330]">Extracted Customer Details</div>
              {r.detail_result ? (
                <>
                  <div>
                    <span className="text-[#5A6577]">Problem:</span>{' '}
                    {r.detail_result.appliance_problem ?? 'null'}
                  </div>
                  <div>
                    <span className="text-[#5A6577]">Landmark:</span>{' '}
                    {r.detail_result.address_landmark ?? 'null'}
                  </div>
                  <div>
                    <span className="text-[#5A6577]">Slot:</span>{' '}
                    <span className="font-mono">
                      {r.detail_result.preferred_time_slot ?? 'null'}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#5A6577]">Language:</span>{' '}
                    <span className="font-mono">{r.detail_result.language_detected}</span>
                  </div>
                  {r.detail_result.missing_fields.length > 0 && (
                    <div className="text-amber-800">
                      Missing: {r.detail_result.missing_fields.join(', ')}
                    </div>
                  )}
                </>
              ) : (
                <div className="text-[#5A6577]">
                  Detail Agent skipped for this routing path.
                </div>
              )}
            </div>

            <div className="border border-[#E5E2DC] rounded p-3 bg-[#FAF9F6] space-y-1.5">
              <div className="font-semibold text-[#1B2330]">Scheduling Decision</div>
              <div>
                <span className="text-[#5A6577]">Technician:</span>{' '}
                {r.assigned_technician_id
                  ? `Tech-${r.assigned_technician_id} (${r.assigned_slot})`
                  : 'None'}
              </div>
              {r.waitlist_promoted_visit_id && (
                <div className="text-emerald-800 font-medium">
                  Promoted Waitlist Visit #{r.waitlist_promoted_visit_id}
                </div>
              )}
              {r.decision_result?.alternative_slots?.length ? (
                <div className="text-amber-800">
                  Alternatives: {r.decision_result.alternative_slots.join(', ')}
                </div>
              ) : null}
              {r.escalation_required && (
                <div className="text-red-800 font-medium">
                  Escalation: {r.escalation_reason}
                </div>
              )}
              <div className="text-[#1B2330] pt-1">
                <strong>Reason:</strong> {r.decision_reason}
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div className="bg-white border border-[#E5E2DC] rounded-md p-6 text-center text-xs text-[#5A6577]">
          No workflow runs yet in this session. Click any scenario button above or run a simulated call.
        </div>
      )}
    </div>
  );
}
