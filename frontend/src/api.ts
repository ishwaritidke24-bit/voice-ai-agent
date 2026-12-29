import type { DashboardOverview, WorkflowRunRecord } from './types';

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    cache: 'no-store',
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    let message = text || `HTTP ${res.status}`;
    try {
      const parsed = JSON.parse(text) as { detail?: string };
      if (parsed?.detail) {
        message = parsed.detail;
      }
    } catch {
      // Keep plain-text response if not JSON
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export function fetchOverview(signal?: AbortSignal): Promise<DashboardOverview> {
  return requestJson<DashboardOverview>('/api/overview', { signal });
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
