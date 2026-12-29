import { useEffect, useState } from 'react';
import type { VisitItem, WorkflowRunRecord } from '../types';
import { StatusBadge } from './StatusBadge';
import { WorkflowProgress } from './WorkflowProgress';

interface Props {
  visits: VisitItem[];
  selectedVisitId: number;
  onSelectVisitId: (id: number) => void;
  latestRun: WorkflowRunRecord | null;
  submitting: boolean;
  onSubmitCall: (payload: {
    visit_id: number;
    call_answered: boolean;
    dtmf_inputs: string[];
    customer_utterances: string[];
  }) => void;
}

const SAMPLE_UTTERANCES = [
  {
    label: 'Hinglish (Complete)',
    text: 'Split AC mein cooling problem hai, near BDA Complex, 2 to 4 pm.',
    dtmf: '1',
  },
  {
    label: 'Hindi (Missing Time)',
    text: 'मेरा फ्रिज ठंडा नहीं हो रहा है, घर सिटी मॉल के पास है।',
    dtmf: '1',
  },
  {
    label: 'Ambiguous Time',
    text: 'Washing Machine drainage blocked, near Water Tank, come sometime after lunch, maybe.',
    dtmf: '3',
  },
  {
    label: 'Contradiction',
    text: 'Actually, I will not be home.',
    dtmf: '1',
  },
  {
    label: 'Burning Smell (Urgent)',
    text: 'There is a burning smell coming from my Microwave near Sony Signal.',
    dtmf: '1',
  },
  {
    label: 'Unknown Repair Cost',
    text: 'How much does Split AC inverter PCB board replacement cost? Near Balewadi High Street, 4 to 6 pm.',
    dtmf: '1',
  },
  {
    label: 'Do Not Call',
    text: 'Do not call me again.',
    dtmf: '1',
  },
];

export function CallSimulator({
  visits,
  selectedVisitId,
  onSelectVisitId,
  latestRun,
  submitting,
  onSubmitCall,
}: Props) {
  const [callAnswered, setCallAnswered] = useState(true);
  const [dtmfKey, setDtmfKey] = useState('1');
  const [utterance, setUtterance] = useState('');

  useEffect(() => {
    if (!visits.some((v) => v.visit_id === selectedVisitId) && visits.length > 0) {
      onSelectVisitId(visits[0].visit_id);
    }
  }, [visits, selectedVisitId, onSelectVisitId]);

  const selectedVisit = visits.find((v) => v.visit_id === selectedVisitId) ?? visits[0];

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedVisit) return;
    onSubmitCall({
      visit_id: selectedVisit.visit_id,
      call_answered: callAnswered,
      dtmf_inputs: callAnswered && dtmfKey ? [dtmfKey] : [],
      customer_utterances: callAnswered && utterance.trim() ? [utterance.trim()] : [],
    });
  };

  const result = latestRun?.result;

  return (
    <div className="space-y-8">
      <div className="border-b border-[#DCD4C6] pb-6">
        <h1 className="text-3xl font-normal tracking-tight text-[#252B27]">
          Process a Customer Request
        </h1>
        <p className="text-base text-[#58605B] mt-2 max-w-3xl">
          Simulate how a customer responds to tomorrow&apos;s confirmation call and see what information is extracted and what appointment decision is made. No real phone calls are placed.
        </p>
      </div>

      <WorkflowProgress active={submitting} />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <form
          onSubmit={handleSubmit}
          className="lg:col-span-5 bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm p-6 space-y-5"
        >
          <div className="flex items-center justify-between border-b border-[#E6DFD3] pb-3">
            <h2 className="text-xl font-normal text-[#252B27]">Call Setup</h2>
            <span className="text-xs font-medium px-2.5 py-0.5 bg-[#FBF5E6] text-[#805B10] border border-[#E8D29B] rounded-sm">
              Simulation Only
            </span>
          </div>

          <div>
            <label className="block text-sm font-semibold text-[#252B27] mb-1.5">
              1. Choose a Customer Visit
            </label>
            <select
              value={selectedVisit?.visit_id ?? ''}
              onChange={(e) => onSelectVisitId(Number(e.target.value))}
              className="w-full border border-[#C9C0AC] rounded-sm px-3 py-2.5 text-base bg-white text-[#252B27]"
            >
              {visits.map((v) => (
                <option key={v.visit_id} value={v.visit_id}>
                  {v.customer_name} — {v.appliance_type} ({v.service_window})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-semibold text-[#252B27] mb-1.5">
              2. Did the Customer Answer?
            </label>
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setCallAnswered(true)}
                className={`py-2.5 text-sm font-medium border rounded-sm cursor-pointer ${
                  callAnswered
                    ? 'bg-[#24483F] text-white border-[#24483F]'
                    : 'bg-white text-[#252B27] border-[#C9C0AC]'
                }`}
              >
                Yes, Answered
              </button>
              <button
                type="button"
                onClick={() => setCallAnswered(false)}
                className={`py-2.5 text-sm font-medium border rounded-sm cursor-pointer ${
                  !callAnswered
                    ? 'bg-[#D5A441] text-[#252B27] border-[#D5A441] font-semibold'
                    : 'bg-white text-[#252B27] border-[#C9C0AC]'
                }`}
              >
                No Answer
              </button>
            </div>
          </div>

          {callAnswered && (
            <>
              <div>
                <label className="block text-sm font-semibold text-[#252B27] mb-1.5">
                  3. Keypad Selection
                </label>
                <div className="grid grid-cols-2 gap-2.5">
                  {[
                    { key: '1', label: '1 · Confirm' },
                    { key: '2', label: '2 · Cancel' },
                    { key: '3', label: '3 · Reschedule' },
                    { key: '7', label: '7 · Invalid Key' },
                  ].map((opt) => (
                    <button
                      key={opt.key}
                      type="button"
                      onClick={() => setDtmfKey(opt.key)}
                      className={`py-2 px-3 text-sm font-medium border rounded-sm cursor-pointer ${
                        dtmfKey === opt.key
                          ? 'bg-[#24483F] text-white border-[#24483F]'
                          : 'bg-white text-[#252B27] border-[#C9C0AC] hover:bg-[#EFE9DC]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-sm font-semibold text-[#252B27] mb-1.5">
                  4. What Did the Customer Say?
                </label>
                <textarea
                  rows={3}
                  value={utterance}
                  onChange={(e) => setUtterance(e.target.value)}
                  placeholder="Type in English, Hindi, or Hinglish (e.g. AC mein cooling problem hai, near Metro Gate 2, 2 to 4 pm)"
                  className="w-full border border-[#C9C0AC] rounded-sm p-3 text-base text-[#252B27] bg-white"
                />
                <div className="mt-2.5 flex flex-wrap gap-2">
                  {SAMPLE_UTTERANCES.map((s) => (
                    <button
                      key={s.label}
                      type="button"
                      onClick={() => {
                        setDtmfKey(s.dtmf);
                        setUtterance(s.text);
                      }}
                      className="px-2.5 py-1 text-xs font-medium border border-[#D4CCB9] rounded-sm bg-[#F5F1E8] hover:bg-[#EFE9DC] text-[#252B27] cursor-pointer"
                    >
                      {s.label}
                    </button>
                  ))}
                </div>
              </div>
            </>
          )}

          <button
            type="submit"
            disabled={submitting || !selectedVisit}
            className="w-full py-3 px-4 text-base font-semibold rounded-sm bg-[#C65D3A] hover:bg-[#AE4E2E] text-white disabled:opacity-50 cursor-pointer transition-colors"
          >
            {submitting ? 'Processing Request...' : 'Run Simulated Call'}
          </button>
        </form>

        <div className="lg:col-span-7 space-y-5">
          {latestRun && result ? (
            <>
              <section className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm p-6 space-y-3">
                <div className="flex items-center justify-between border-b border-[#E6DFD3] pb-3">
                  <h3 className="text-xl font-normal text-[#252B27]">
                    1. Customer Response
                  </h3>
                  <StatusBadge status={result.call_outcome} />
                </div>
                <div className="space-y-2.5 max-h-56 overflow-y-auto pr-1">
                  {(result.calling_result?.transcript ?? []).map((t, idx) => (
                    <div
                      key={idx}
                      className={`p-3 rounded-sm border text-sm ${
                        t.speaker === 'agent'
                          ? 'bg-[#F5F1E8] border-[#DCD4C6]'
                          : t.speaker === 'customer'
                            ? 'bg-[#EBF2EF] border-[#B8CFC6]'
                            : 'bg-[#FBF5E6] border-[#E8D29B]'
                      }`}
                    >
                      <div className="text-xs font-semibold uppercase tracking-wide text-[#58605B] mb-0.5">
                        {t.speaker === 'agent'
                          ? 'Automated Greeting'
                          : t.speaker === 'customer'
                            ? 'Customer'
                            : 'System Note'}
                        {t.dtmf_key ? ` · Pressed ${t.dtmf_key}` : ''}
                      </div>
                      <div className="text-base text-[#252B27]">{t.text}</div>
                    </div>
                  ))}
                </div>
              </section>

              <section className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm p-6 space-y-3">
                <h3 className="text-xl font-normal text-[#252B27] border-b border-[#E6DFD3] pb-3">
                  2. Extracted Information
                </h3>
                {result.detail_result ? (
                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-base">
                    <div>
                      <dt className="text-sm text-[#58605B]">Reported Repair Issue</dt>
                      <dd className="font-medium text-[#252B27] mt-0.5">
                        {result.detail_result.appliance_problem || (
                          <span className="italic text-[#58605B] font-normal">Not provided</span>
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-sm text-[#58605B]">Landmark</dt>
                      <dd className="font-medium text-[#252B27] mt-0.5">
                        {result.detail_result.address_landmark || (
                          <span className="italic text-[#58605B] font-normal">Not provided</span>
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-sm text-[#58605B]">Preferred Appointment Time</dt>
                      <dd className="font-medium font-mono text-sm text-[#252B27] mt-0.5">
                        {result.detail_result.preferred_time_slot || (
                          <span className="italic font-sans text-base text-[#805B10] font-normal">
                            Not confirmed / ambiguous
                          </span>
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-sm text-[#58605B]">Language</dt>
                      <dd className="font-medium text-[#252B27] mt-0.5 uppercase">
                        {result.detail_result.language_detected}
                      </dd>
                    </div>
                  </dl>
                ) : (
                  <p className="text-base text-[#58605B]">
                    No detail extraction was needed for this response.
                  </p>
                )}
              </section>

              <section className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm p-6 space-y-3">
                <div className="flex items-center justify-between border-b border-[#E6DFD3] pb-3">
                  <h3 className="text-xl font-normal text-[#252B27]">
                    3. Final Appointment Decision
                  </h3>
                  <StatusBadge status={result.booking_status} />
                </div>
                <div className="space-y-2 text-base">
                  {result.assigned_technician_id && (
                    <div className="text-[#24483F] font-semibold">
                      Assigned to Technician {result.assigned_technician_id} ({result.assigned_slot})
                    </div>
                  )}
                  {result.waitlist_promoted_visit_id && (
                    <div className="text-[#24483F] font-semibold">
                      Waiting customer promoted into freed slot (Visit #{result.waitlist_promoted_visit_id})
                    </div>
                  )}
                  {result.escalation_required && (
                    <div className="p-3 bg-[#FBF0EC] border border-[#E7B5A5] rounded-sm text-[#A44425]">
                      <strong>Needs Human Attention:</strong> {result.escalation_reason}
                    </div>
                  )}
                  <p className="text-[#252B27]">
                    <span className="font-semibold">Reason:</span> {result.decision_reason}
                  </p>
                </div>
              </section>
            </>
          ) : (
            <div className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm p-12 text-center text-base text-[#58605B]">
              Choose a customer visit on the left and click &ldquo;Run Simulated Call&rdquo; to see the customer response, extracted details, and final appointment decision.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
