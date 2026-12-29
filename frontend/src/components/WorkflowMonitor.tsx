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
  const lastStep = steps[steps.length - 1] ?? null;

  const plainStages = [
    {
      key: 'calling_agent',
      title: '1. Contacting customer',
      desc: 'Greets the customer, records keypad choices (confirm, cancel, reschedule), and respects do-not-call requests.',
    },
    {
      key: 'detail_agent',
      title: '2. Understanding the repair request',
      desc: 'Reads English, Hindi, or Hinglish replies to capture the appliance issue, landmark, and preferred time.',
    },
    {
      key: 'decision_agent',
      title: '3. Checking technician availability',
      desc: 'Verifies open technician windows, prevents double booking, and promotes waiting customers on cancellation.',
    },
    {
      key: 'final_outcome',
      title: '4. Confirming the appointment or requesting human help',
      desc: r
        ? r.escalation_required
          ? 'Sent to your dispatch team for human review.'
          : 'Appointment finalized in the schedule.'
        : 'Waiting for a request to run.',
    },
  ];

  return (
    <div className="space-y-8">
      <div className="border-b border-[#DCD4C6] pb-6">
        <h1 className="text-3xl font-normal tracking-tight text-[#252B27]">
          Workflow Monitor
        </h1>
        <p className="text-base text-[#58605B] mt-2 max-w-3xl">
          Follow how each customer request moves through the system in four clear steps, or run any of the eight assignment test cases below.
        </p>
      </div>

      <WorkflowProgress active={runningScenario !== null} />

      <section className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm p-6 space-y-5">
        <h2 className="text-xl font-normal text-[#252B27]">Four-Step Process</h2>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {plainStages.map((stage) => {
            const executed =
              stage.key === 'final_outcome' ? Boolean(r) : steps.includes(stage.key);
            const isCurrent =
              stage.key === 'final_outcome'
                ? Boolean(r)
                : lastStep === stage.key && !r?.escalation_required;
            return (
              <div
                key={stage.key}
                className={`border rounded-sm p-4 flex flex-col justify-between ${
                  isCurrent
                    ? 'border-[#24483F] bg-[#EBF2EF]'
                    : executed
                      ? 'border-[#B8CFC6] bg-[#F5F1E8]'
                      : 'border-[#DCD4C6] bg-white'
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <span
                      className={`text-xs font-semibold uppercase tracking-wide px-2 py-0.5 rounded-sm ${
                        executed
                          ? 'bg-[#24483F] text-white'
                          : 'bg-[#EFE9DC] text-[#58605B]'
                      }`}
                    >
                      {isCurrent ? 'Final Step' : executed ? 'Completed' : 'Standby'}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold text-[#252B27]">
                    {stage.title}
                  </h3>
                  <p className="text-sm text-[#58605B] mt-1.5">{stage.desc}</p>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      <section className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm p-6 space-y-4">
        <div>
          <h2 className="text-xl font-normal text-[#252B27]">
            Test Assignment Scenarios
          </h2>
          <p className="text-sm text-[#58605B] mt-0.5">
            Run any scenario below to verify routing, scheduling, and safety escalations.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          {scenarios.map((s) => (
            <button
              key={s.key}
              type="button"
              disabled={runningScenario !== null}
              onClick={() => onRunScenario(s.key)}
              className="px-3.5 py-2 text-sm font-medium border border-[#C9C0AC] rounded-sm bg-white hover:bg-[#EFE9DC] text-[#252B27] disabled:opacity-50 cursor-pointer"
            >
              {runningScenario === s.key ? 'Running...' : `${s.title}`}
            </button>
          ))}
        </div>
      </section>

      {latest && r && (
        <section className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E6DFD3] pb-3">
            <div>
              <h2 className="text-xl font-normal text-[#252B27]">
                Latest Result — Visit #{r.visit_id}
              </h2>
              <div className="text-sm text-[#58605B] mt-0.5">
                Steps executed: {r.agent_steps.join(' → ')}
              </div>
            </div>
            <StatusBadge status={r.booking_status} />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-5 text-base">
            <div>
              <div className="text-sm font-semibold text-[#58605B] mb-1">
                Customer Input
              </div>
              <p className="text-[#252B27]">
                {latest.customer_utterances.length
                  ? latest.customer_utterances.join(' | ')
                  : `Keypad: ${latest.dtmf_inputs.join(', ') || 'No answer'}`}
              </p>
            </div>
            <div>
              <div className="text-sm font-semibold text-[#58605B] mb-1">
                Scheduling Decision
              </div>
              <p className="text-[#252B27]">
                {r.assigned_technician_id
                  ? `Technician ${r.assigned_technician_id} (${r.assigned_slot})`
                  : r.waitlist_promoted_visit_id
                    ? `Promoted waiting visit #${r.waitlist_promoted_visit_id}`
                    : 'No automatic booking made'}
              </p>
            </div>
            <div>
              <div className="text-sm font-semibold text-[#58605B] mb-1">
                Explanation
              </div>
              <p className="text-[#252B27]">
                {r.escalation_reason || r.decision_reason}
              </p>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
