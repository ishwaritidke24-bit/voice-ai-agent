import { useCallback, useEffect, useRef, useState } from 'react';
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
  | 'simulator'
  | 'workflow'
  | 'escalations'
  | 'activity';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'overview', label: 'Overview' },
  { key: 'dispatch', label: 'Technician Schedule' },
  { key: 'simulator', label: 'Process a Request' },
  { key: 'workflow', label: 'Workflow Monitor' },
  { key: 'escalations', label: 'Needs Attention' },
  { key: 'activity', label: 'Activity' },
];

export function App() {
  const [tab, setTab] = useState<TabKey>('overview');
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedVisitId, setSelectedVisitId] = useState<number>(1);
  const [submittingCall, setSubmittingCall] = useState(false);
  const [runningScenario, setRunningScenario] = useState<string | null>(null);
  const refreshInFlightRef = useRef(false);

  const loadOverview = useCallback(async () => {
    if (refreshInFlightRef.current) {
      return;
    }
    refreshInFlightRef.current = true;
    setRefreshing(true);
    setError(null);
    try {
      const res = await fetchOverview();
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to reach the dispatch backend on /api/overview.'
      );
    } finally {
      refreshInFlightRef.current = false;
      setLoading(false);
      setRefreshing(false);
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
      setError(err instanceof Error ? err.message : 'Could not process request.');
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
      setError(err instanceof Error ? err.message : 'Could not reset demo data.');
    }
  };

  const isLiveMode = data?.mode === 'live_database';
  const attentionCount = data?.escalations.length ?? 0;

  return (
    <div className="min-h-screen bg-[#F5F1E8] text-[#252B27] flex flex-col lg:flex-row">
      {/* Desktop Editorial Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-64 lg:fixed lg:inset-y-0 bg-[#EFE9DC] border-r border-[#DCD4C6] px-5 py-7 justify-between">
        <div className="space-y-8">
          <div className="border-b border-[#DCD4C6] pb-5">
            <div className="font-editorial text-2xl tracking-tight text-[#24483F]">
              Shramii
            </div>
            <div className="text-sm text-[#58605B] mt-0.5">
              Field Operations Console
            </div>
          </div>

          <nav className="space-y-1.5">
            {TABS.map((t) => {
              const active = tab === t.key;
              return (
                <button
                  key={t.key}
                  type="button"
                  onClick={() => setTab(t.key)}
                  className={`w-full text-left px-3.5 py-2.5 text-base rounded-sm flex items-center justify-between transition-colors cursor-pointer ${
                    active
                      ? 'bg-[#24483F] text-white font-medium'
                      : 'text-[#252B27] hover:bg-[#E5DEC9]'
                  }`}
                >
                  <span>{t.label}</span>
                  {t.key === 'escalations' && attentionCount > 0 && (
                    <span
                      className={`px-2 py-0.5 text-xs font-mono rounded-sm ${
                        active
                          ? 'bg-[#C65D3A] text-white'
                          : 'bg-[#FBF0EC] text-[#A44425] border border-[#E7B5A5]'
                      }`}
                    >
                      {attentionCount}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-[#DCD4C6] pt-5 space-y-3">
          <div className="text-xs uppercase tracking-wider text-[#58605B] font-semibold">
            Environment
          </div>
          <div
            className={`text-sm font-medium px-2.5 py-1.5 rounded-sm border ${
              isLiveMode
                ? 'bg-[#EBF2EF] text-[#24483F] border-[#B8CFC6]'
                : 'bg-[#FBF5E6] text-[#805B10] border-[#E8D29B]'
            }`}
          >
            {isLiveMode ? 'Live PostgreSQL & MongoDB' : 'Offline Demo Simulation'}
          </div>
          <div className="flex flex-col gap-2 pt-1">
            <button
              type="button"
              disabled={refreshing}
              onClick={() => void loadOverview()}
              className="w-full py-2 px-3 text-sm font-medium border border-[#C9C0AC] rounded-sm bg-[#FBF9F4] hover:bg-white text-[#252B27] disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer"
            >
              {refreshing ? 'Refreshing...' : 'Refresh Schedule'}
            </button>
            {!isLiveMode && (
              <button
                type="button"
                onClick={handleReset}
                className="w-full py-2 px-3 text-sm font-medium border border-[#C9C0AC] rounded-sm bg-transparent hover:bg-[#E5DEC9] text-[#252B27] cursor-pointer"
              >
                Reset Demo Data
              </button>
            )}
          </div>
        </div>
      </aside>

      {/* Tablet & Mobile Header */}
      <header className="lg:hidden bg-[#EFE9DC] border-b border-[#DCD4C6] px-5 py-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="font-editorial text-2xl text-[#24483F]">Shramii</span>
            <span className="ml-2.5 text-sm text-[#58605B]">
              Field Operations Console
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={refreshing}
              onClick={() => void loadOverview()}
              className="px-3 py-1.5 text-sm font-medium border border-[#C9C0AC] rounded-sm bg-[#FBF9F4] text-[#252B27] disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer"
            >
              {refreshing ? 'Refreshing...' : 'Refresh'}
            </button>
            {!isLiveMode && (
              <button
                type="button"
                onClick={handleReset}
                className="px-3 py-1.5 text-sm font-medium border border-[#C9C0AC] rounded-sm bg-transparent text-[#252B27] cursor-pointer"
              >
                Reset
              </button>
            )}
          </div>
        </div>

        <nav className="flex flex-wrap gap-2">
          {TABS.map((t) => {
            const active = tab === t.key;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setTab(t.key)}
                className={`px-3 py-1.5 text-sm rounded-sm border cursor-pointer ${
                  active
                    ? 'bg-[#24483F] text-white border-[#24483F] font-medium'
                    : 'bg-[#FBF9F4] text-[#252B27] border-[#DCD4C6]'
                }`}
              >
                {t.label}
                {t.key === 'escalations' && attentionCount > 0 && (
                  <span className="ml-1.5 px-1.5 py-0.5 text-xs bg-[#C65D3A] text-white rounded-sm">
                    {attentionCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 lg:pl-64">
        <div className="max-w-6xl mx-auto px-6 lg:px-10 py-8">
          {refreshing && data && (
            <div
              role="status"
              className="mb-5 px-4 py-2.5 border border-[#E8D29B] bg-[#FBF5E6] text-[#805B10] text-sm font-medium rounded-sm"
            >
              Refreshing schedule from backend...
            </div>
          )}

          {error && (
            <div className="mb-6 p-4 border border-[#E7B5A5] bg-[#FBF0EC] text-[#A44425] text-base rounded-sm flex flex-wrap items-center justify-between gap-3">
              <span>{error}</span>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => void loadOverview()}
                  className="px-3 py-1 text-sm bg-white border border-[#E7B5A5] rounded-sm font-medium cursor-pointer"
                >
                  Retry
                </button>
                <button
                  type="button"
                  onClick={() => setError(null)}
                  className="text-sm underline font-medium cursor-pointer"
                >
                  Dismiss
                </button>
              </div>
            </div>
          )}

          {loading && !data ? (
            <div className="bg-[#FBF9F4] border border-[#DCD4C6] rounded-sm p-12 text-center space-y-2">
              <div className="text-lg font-medium text-[#252B27]">
                Loading dispatch schedule...
              </div>
              <div className="text-base text-[#58605B]">
                Retrieving customer visits, technician lanes, and waiting list.
              </div>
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
              {tab === 'workflow' && (
                <WorkflowMonitor
                  runs={data.workflow_runs}
                  scenarios={data.scenarios}
                  runningScenario={runningScenario}
                  onRunScenario={handleRunScenario}
                />
              )}
              {tab === 'escalations' && (
                <EscalationQueue escalations={data.escalations} />
              )}
              {tab === 'activity' && <ActivityLog events={data.activity_log} />}
            </>
          ) : null}
        </div>
      </main>
    </div>
  );
}

export default App;
