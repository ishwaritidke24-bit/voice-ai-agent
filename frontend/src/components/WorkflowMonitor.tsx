import type { ScenarioMeta, WorkflowRunRecord } from '../types';
import { StatusBadge } from './StatusBadge';
import { WorkflowProgress } from './WorkflowProgress';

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
    <div className="space-y-6">
      <WorkflowProgress active={runningScenario !== null} />

      <div className="bg-white border border-[#E5E2DC] rounded-md p-5">
        <div className="mb-4">
          <h2 className="text-base font-semibold text-[#1B2330]">
            Multi-Agent Workflow Stages
          </h2>
          <p className="text-sm text-[#5A6577] mt-0.5">
            Each call moves through Calling, Detail Extraction, and Scheduling Decision with automatic routing to human review when needed.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-4">
          {[
            {
              key: 'calling_agent',
              title: '1. Calling Agent',
              desc: 'Handles keypad 1/2/3, invalid keys, no answer, and do-not-call opt-outs.',
            },
            {
              key: 'detail_agent',
              title: '2. Detail Agent',
              desc: 'Extracts problem, landmark, and time in EN/HI/Hinglish; checks FAQ/prices.',
            },
            {
              key: 'decision_agent',
              title: '3. Decision Agent',
              desc: 'Checks technician capacity, prevents double booking, and fills cancellations.',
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
                className={`border rounded p-4 ${
                  active
                    ? 'border-emerald-300 bg-emerald-50/40'
                    : 'border-[#E5E2DC] bg-[#FAF9F6]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-[#1B2330]">
                    {stage.title}
                  </span>
                  <span
                    className={`text-xs font-mono px-2 py-0.5 rounded ${
                      active
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-stone-200 text-stone-600'
                    }`}
                  >
                    {active ? 'RAN' : 'IDLE'}
                  </span>
                </div>
                <p className="text-sm text-[#5A6577] mt-1.5">{stage.desc}</p>
              </div>
            );
          })}
        </div>

        <div className="text-sm text-[#5A6577] border-t border-[#ECEAE4] pt-3.5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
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

      <div className="bg-white border border-[#E5E2DC] rounded-md p-5">
        <h3 className="text-sm font-semibold text-[#1B2330] mb-3">
          Run Preset Assignment Scenarios
        </h3>
        <div className="flex flex-wrap gap-2.5">
          {scenarios.map((s) => (
            <button
              key={s.key}
              type="button"
              disabled={runningScenario !== null}
              onClick={() => onRunScenario(s.key)}
              className="px-3.5 py-2 text-sm font-medium border border-[#D4CFC7] rounded bg-[#FAF9F6] hover:bg-[#EFECE6] text-[#1B2330] disabled:opacity-50 cursor-pointer"
            >
              {runningScenario === s.key ? 'Running...' : `[${s.key}] ${s.title}`}
            </button>
          ))}
        </div>
      </div>

      {latest && r ? (
        <div className="bg-white border border-[#E5E2DC] rounded-md p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#ECEAE4] pb-3">
            <div>
              <h3 className="text-base font-semibold text-[#1B2330]">
                Latest Execution — Visit #{r.visit_id} (Customer #{r.customer_id})
              </h3>
              <div className="text-sm font-mono text-[#5A6577] mt-0.5">
                Path: {r.agent_steps.join(' -> ')}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge status={r.workflow_status} />
              <StatusBadge status={r.booking_status} />
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 text-sm">
            <div className="border border-[#E5E2DC] rounded p-4 bg-[#FAF9F6] space-y-2">
              <div className="font-semibold text-[#1B2330]">Input &amp; Calling Output</div>
              <div>
                <span className="text-[#5A6577]">Keypad:</span>{' '}
                <span className="font-mono">
                  {latest.dtmf_inputs.length ? latest.dtmf_inputs.join(', ') : 'None'}
                </span>
              </div>
              <div>
                <span className="text-[#5A6577]">Message:</span>{' '}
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

            <div className="border border-[#E5E2DC] rounded p-4 bg-[#FAF9F6] space-y-2">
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
                  Detail extraction skipped for this routing path.
                </div>
              )}
            </div>

            <div className="border border-[#E5E2DC] rounded p-4 bg-[#FAF9F6] space-y-2">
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
        <div className="bg-white border border-[#E5E2DC] rounded-md p-8 text-center text-sm text-[#5A6577]">
          No workflow runs yet in this session. Select any scenario above or run a simulated call.
        </div>
      )}
    </div>
  );
}
