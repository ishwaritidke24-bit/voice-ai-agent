import { useCallback, useEffect, useState } from 'react';
import {
  fetchOverview,
  resetSimulation,
  runPresetScenario,
  simulateCall,
} from './api';
import { ActivityLog } from './components/ActivityLog';
import { CallSimulator } from './components/CallSimulator';
import { EscalationQueue } from './components/EscalationQueue';
import { OperationsOverview } from './components/OperationsOverview';
import { TechnicianDispatch } from './components/TechnicianDispatch';
import { WorkflowMonitor } from './components/WorkflowMonitor';
import type { DashboardOverview } from './types';

type TabKey =
  | 'overview'
  | 'dispatch'
  | 'workflow'
  | 'simulator'
  | 'escalations'
  | 'activity';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'overview', label: "Today's Dispatch" },
  { key: 'dispatch', label: 'Technician Allocation' },
  { key: 'workflow', label: 'Workflow Monitor' },
  { key: 'simulator', label: 'Call Simulator' },
  { key: 'escalations', label: 'Human Escalations' },
  { key: 'activity', label: 'Dispatch Activity' },
];

export function App() {
  const [tab, setTab] = useState<TabKey>('overview');
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedVisitId, setSelectedVisitId] = useState<number>(1);
  const [submittingCall, setSubmittingCall] = useState(false);
  const [runningScenario, setRunningScenario] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchOverview();
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Failed to connect to FastAPI backend on /api/overview.'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const handleSimulateCall = async (payload: {
    visit_id: number;
    call_answered: boolean;
    dtmf_inputs: string[];
    customer_utterances: string[];
  }) => {
    setSubmittingCall(true);
    setError(null);
    try {
      const res = await simulateCall(payload);
      setData(res.overview);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Call simulation failed.');
    } finally {
      setSubmittingCall(false);
    }
  };

  const handleRunScenario = async (key: string) => {
    setRunningScenario(key);
    setError(null);
    try {
      const res = await runPresetScenario(key);
      setData(res.overview);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Scenario execution failed.');
    } finally {
      setRunningScenario(null);
    }
  };

  const handleReset = async () => {
    setError(null);
    try {
      const res = await resetSimulation();
      setData(res.overview);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reset simulation.');
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#F7F6F2] text-[#1B2330]">
      <header className="bg-white border-b border-[#E5E2DC] px-4 lg:px-6 py-3">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-base font-semibold tracking-tight text-[#1B2330]">
                Shramii Field Dispatch Control
              </h1>
              <span className="text-[11px] font-mono px-2 py-0.5 bg-amber-50 text-amber-900 border border-amber-200 rounded">
                {data?.mode_label ?? 'Offline Deterministic Simulation'}
              </span>
            </div>
            <p className="text-xs text-[#5A6577]">
              Home Appliance Repair Operations · Confirmation, Extraction &amp; Technician Allocation
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleReset}
              className="px-3 py-1.5 text-xs font-medium border border-[#D4CFC7] rounded bg-[#FAF9F6] hover:bg-[#EFECE6] text-[#1B2330] cursor-pointer"
            >
              Reset Seed Data
            </button>
          </div>
        </div>

        <nav className="max-w-7xl mx-auto mt-3 flex flex-wrap gap-1.5">
          {TABS.map((t) => {
            const active = tab === t.key;
            const badge =
              t.key === 'escalations' && data?.escalations.length
                ? data.escalations.length
                : null;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setTab(t.key)}
                className={`px-3 py-1.5 text-xs font-medium rounded border cursor-pointer ${
                  active
                    ? 'bg-[#1B2330] text-white border-[#1B2330]'
                    : 'bg-white text-[#444E5E] border-[#E5E2DC] hover:bg-[#FAF9F6]'
                }`}
              >
                {t.label}
                {badge !== null && (
                  <span className="ml-1.5 px-1.5 py-0.2 bg-red-600 text-white rounded text-[10px] font-mono">
                    {badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 lg:px-6 py-5">
        {error && (
          <div className="mb-4 p-3 border border-red-300 bg-red-50 text-red-900 text-xs rounded flex items-center justify-between">
            <span>{error}</span>
            <button
              type="button"
              onClick={() => setError(null)}
              className="underline font-medium cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {loading && !data ? (
          <div className="bg-white border border-[#E5E2DC] rounded-md p-8 text-center text-xs text-[#5A6577]">
            Loading dispatch state from FastAPI backend...
          </div>
        ) : data ? (
          <>
            {tab === 'overview' && (
              <OperationsOverview
                data={data}
                onSelectVisitForCall={(id) => {
                  setSelectedVisitId(id);
                  setTab('simulator');
                }}
              />
            )}
            {tab === 'dispatch' && (
              <TechnicianDispatch
                technicians={data.technicians}
                waitingList={data.waiting_list}
              />
            )}
            {tab === 'workflow' && (
              <WorkflowMonitor
                runs={data.workflow_runs}
                scenarios={data.scenarios}
                runningScenario={runningScenario}
                onRunScenario={handleRunScenario}
              />
            )}
            {tab === 'simulator' && (
              <CallSimulator
                visits={data.visits}
                selectedVisitId={selectedVisitId}
                onSelectVisitId={setSelectedVisitId}
                latestRun={data.workflow_runs[0] ?? null}
                submitting={submittingCall}
                onSubmitCall={handleSimulateCall}
              />
            )}
            {tab === 'escalations' && (
              <EscalationQueue escalations={data.escalations} />
            )}
            {tab === 'activity' && <ActivityLog events={data.activity_log} />}
          </>
        ) : null}
      </main>
    </div>
  );
}

export default App;
