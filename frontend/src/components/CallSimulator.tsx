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

  return (
    <div className="space-y-5">
      <WorkflowProgress active={submitting} />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <form
          onSubmit={handleSubmit}
          className="lg:col-span-5 bg-white border border-[#E5E2DC] rounded-md p-5 space-y-5"
        >
          <div className="border-b border-[#ECEAE4] pb-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-[#1B2330]">
                Demo Call Simulator
              </h2>
              <span className="text-xs font-mono px-2.5 py-0.5 bg-amber-50 text-amber-900 border border-amber-200 rounded">
                SIMULATED CALL
              </span>
            </div>
            <p className="text-sm text-[#5A6577] mt-1">
              Test how the system handles customer responses. No real phone calls are placed.
            </p>
          </div>

          <div>
            <label className="block text-sm font-semibold text-[#1B2330] mb-1.5">
              1. Select Customer Visit
            </label>
            <select
              value={selectedVisit?.visit_id ?? ''}
              onChange={(e) => onSelectVisitId(Number(e.target.value))}
              className="w-full border border-[#D4CFC7] rounded px-3 py-2.5 text-sm bg-white text-[#1B2330]"
            >
              {visits.map((v) => (
                <option key={v.visit_id} value={v.visit_id}>
                  #{v.visit_id} · {v.customer_name} ({v.appliance_type}, {v.service_window}) [{v.status}]
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-semibold text-[#1B2330] mb-1.5">
              2. Did the Customer Answer?
            </label>
            <div className="flex gap-2.5">
              <button
                type="button"
                onClick={() => setCallAnswered(true)}
                className={`flex-1 py-2 text-sm font-medium border rounded cursor-pointer ${
                  callAnswered
                    ? 'bg-[#1B2330] text-white border-[#1B2330]'
                    : 'bg-white text-[#1B2330] border-[#D4CFC7]'
                }`}
              >
                Answered
              </button>
              <button
                type="button"
                onClick={() => setCallAnswered(false)}
                className={`flex-1 py-2 text-sm font-medium border rounded cursor-pointer ${
                  !callAnswered
                    ? 'bg-amber-700 text-white border-amber-700'
                    : 'bg-white text-[#1B2330] border-[#D4CFC7]'
                }`}
              >
                No Answer
              </button>
            </div>
          </div>

          {callAnswered && (
            <>
              <div>
                <label className="block text-sm font-semibold text-[#1B2330] mb-1.5">
                  3. Keypad Selection
                </label>
                <div className="grid grid-cols-2 gap-2">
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
                      className={`py-2 px-3 text-sm font-mono border rounded cursor-pointer ${
                        dtmfKey === opt.key
                          ? 'bg-[#1B2330] text-white border-[#1B2330]'
                          : 'bg-[#FAF9F6] text-[#1B2330] border-[#D4CFC7] hover:bg-[#EFECE6]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-sm font-semibold text-[#1B2330] mb-1.5">
                  4. Customer Message (English, Hindi, or Hinglish)
                </label>
                <textarea
                  rows={3}
                  value={utterance}
                  onChange={(e) => setUtterance(e.target.value)}
                  placeholder="e.g., AC mein cooling problem hai, near Metro Gate 2, 2 to 4 pm."
                  className="w-full border border-[#D4CFC7] rounded p-3 text-sm text-[#1B2330] bg-white"
                />
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {SAMPLE_UTTERANCES.map((s) => (
                    <button
                      key={s.label}
                      type="button"
                      onClick={() => {
                        setDtmfKey(s.dtmf);
                        setUtterance(s.text);
                      }}
                      className="px-2.5 py-1 text-xs border border-[#D4CFC7] rounded bg-[#FAF9F6] hover:bg-[#EFECE6] text-[#444E5E] cursor-pointer"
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
            className="w-full py-2.5 px-4 text-sm font-semibold rounded bg-[#B45309] hover:bg-[#92400E] text-white disabled:opacity-50 cursor-pointer"
          >
            {submitting ? 'Running Workflow...' : 'Run Simulated Call'}
          </button>
        </form>

        <div className="lg:col-span-7 bg-white border border-[#E5E2DC] rounded-md p-5 flex flex-col">
          <div className="border-b border-[#ECEAE4] pb-3 flex items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-[#1B2330]">
                Call Transcript &amp; Outcome
              </h3>
              <p className="text-sm text-[#5A6577] mt-0.5">
                Conversation record and final scheduling decision.
              </p>
            </div>
            {latestRun && <StatusBadge status={latestRun.result.booking_status} />}
          </div>

          {latestRun ? (
            <div className="mt-4 space-y-4 flex-1">
              <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                {(latestRun.result.calling_result?.transcript ?? []).map((t, idx) => (
                  <div
                    key={idx}
                    className={`p-3 rounded border text-sm ${
                      t.speaker === 'agent'
                        ? 'bg-[#FAF9F6] border-[#E5E2DC]'
                        : t.speaker === 'customer'
                          ? 'bg-emerald-50/40 border-emerald-200'
                          : 'bg-amber-50 border-amber-200'
                    }`}
                  >
                    <div className="font-mono font-semibold uppercase text-xs text-[#5A6577] mb-1">
                      {t.speaker}
                      {t.dtmf_key ? ` · Key ${t.dtmf_key}` : ''}
                    </div>
                    <div className="text-[#1B2330]">{t.text}</div>
                  </div>
                ))}
              </div>

              <div className="border-t border-[#ECEAE4] pt-4 text-sm space-y-2">
                <div>
                  <span className="font-semibold text-[#1B2330]">Steps Executed:</span>{' '}
                  <span className="font-mono text-[#5A6577]">
                    {latestRun.result.agent_steps.join(' -> ')}
                  </span>
                </div>
                {latestRun.result.assigned_technician_id && (
                  <div className="text-emerald-800 font-medium">
                    Technician Assigned: Tech-{latestRun.result.assigned_technician_id} (
                    {latestRun.result.assigned_slot})
                  </div>
                )}
                {latestRun.result.waitlist_promoted_visit_id && (
                  <div className="text-emerald-800 font-medium">
                    Waiting Customer Promoted: New Visit #{latestRun.result.waitlist_promoted_visit_id}
                  </div>
                )}
                {latestRun.result.escalation_required && (
                  <div className="text-red-800 font-medium">
                    Human Review Needed: {latestRun.result.escalation_reason}
                  </div>
                )}
                <div className="text-[#1B2330]">
                  <span className="font-semibold">Decision Summary:</span>{' '}
                  {latestRun.result.decision_reason}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center py-12 text-sm text-[#5A6577]">
              Select a visit and click &ldquo;Run Simulated Call&rdquo; to see the conversation and outcome.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
