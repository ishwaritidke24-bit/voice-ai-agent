export interface VisitItem {
  visit_id: number;
  customer_id: number;
  customer_name: string;
  customer_phone: string;
  appliance_type: string;
  issue_description: string;
  landmark: string;
  service_window: string;
  scheduled_date: string;
  assigned_technician_id: number | null;
  assigned_technician_name: string;
  status: string;
  is_from_waitlist: boolean;
  do_not_call: boolean;
}

export interface TechSlot {
  time_slot: string;
  occupied: boolean;
  visit: VisitItem | null;
}

export interface TechnicianLane {
  technician_id: number;
  name: string;
  specialty: string;
  slots: TechSlot[];
}

export interface WaitingListItem {
  waitlist_id: number;
  customer_id: number;
  customer_name: string;
  landmark: string;
  preferred_slot: string;
  priority: number;
  issue_description: string;
  status: string;
}

export interface EscalationItem {
  visit_id: number;
  customer_id: number;
  customer_name: string;
  reason: string;
  original_response: string;
  urgency: 'URGENT' | 'STANDARD';
  workflow_stage: string;
  status: string;
  timestamp: string;
}

export interface ActivityItem {
  timestamp: string;
  event_type: string;
  visit_id: number;
  customer_name: string;
  summary: string;
}

export interface TranscriptTurn {
  speaker: 'agent' | 'customer' | 'system';
  text: string;
  dtmf_key: string | null;
  timestamp: string;
}

export interface WorkflowRunRecord {
  timestamp: string;
  dtmf_inputs: string[];
  customer_utterances: string[];
  result: {
    visit_id: number;
    customer_id: number;
    workflow_status: string;
    call_outcome: string;
    booking_status: string;
    assigned_technician_id: number | null;
    assigned_slot: string | null;
    waitlist_promoted_visit_id: number | null;
    escalation_required: boolean;
    escalation_reason: string | null;
    decision_reason: string;
    error_message: string | null;
    agent_steps: string[];
    calling_result: {
      call_status: string;
      customer_response: string | null;
      appointment_status: string;
      do_not_call: boolean;
      contradiction_detected: boolean;
      transcript: TranscriptTurn[];
      reason: string;
    } | null;
    detail_result: {
      appliance_problem: string | null;
      address_landmark: string | null;
      preferred_time_slot: string | null;
      language_detected: string;
      missing_fields: string[];
      clarification_question: string | null;
      is_urgent_safety_issue: boolean;
      is_unsupported_appliance: boolean;
      ambiguous_slot: boolean;
      unknown_cost_query: boolean;
      rag_cost_found: boolean | null;
      escalation_reason: string | null;
      original_customer_text: string;
    } | null;
    decision_result: {
      action: string;
      assigned_technician_id: number | null;
      time_slot: string | null;
      alternative_slots: string[];
      waitlist_promoted_visit_id: number | null;
      booking_status: string;
      escalation_required: boolean;
      escalation_reason: string | null;
      decision_reason: string;
      success: boolean;
    } | null;
  };
}

export interface ScenarioMeta {
  key: string;
  title: string;
  visit_id: number;
}

export interface DashboardOverview {
  mode: string;
  mode_label: string;
  scheduled_date: string;
  summary: {
    total_visits: number;
    available_technicians: number;
    waiting_list_count: number;
    confirmed_or_scheduled: number;
    cancelled: number;
    pending: number;
    escalated_or_attention: number;
  };
  visits: VisitItem[];
  technicians: TechnicianLane[];
  waiting_list: WaitingListItem[];
  escalations: EscalationItem[];
  activity_log: ActivityItem[];
  workflow_runs: WorkflowRunRecord[];
  scenarios: ScenarioMeta[];
}
