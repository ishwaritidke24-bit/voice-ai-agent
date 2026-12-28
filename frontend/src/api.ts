import type { DashboardOverview, WorkflowRunRecord } from './types';

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export function fetchOverview(): Promise<DashboardOverview> {
  return requestJson<DashboardOverview>('/api/overview');
}

export function simulateCall(payload: {
  visit_id: number;
  call_answered: boolean;
  dtmf_inputs: string[];
  customer_utterances: string[];
}): Promise<{ run: WorkflowRunRecord; overview: DashboardOverview }> {
  return requestJson('/api/simulate-call', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function runPresetScenario(
  scenarioKey: string
): Promise<{
  run: WorkflowRunRecord;
  follow_up_run?: WorkflowRunRecord;
  overview: DashboardOverview;
}> {
  return requestJson(`/api/scenarios/${encodeURIComponent(scenarioKey)}`, {
    method: 'POST',
  });
}

export function resetSimulation(): Promise<{ status: string; overview: DashboardOverview }> {
  return requestJson('/api/reset', { method: 'POST' });
}
