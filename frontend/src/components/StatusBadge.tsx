interface StatusBadgeProps {
  status: string;
}

const STATUS_STYLES: Record<string, string> = {
  SCHEDULED: 'bg-[#EBF2EF] text-[#24483F] border-[#B8CFC6]',
  CONFIRMED: 'bg-[#EBF2EF] text-[#24483F] border-[#B8CFC6]',
  PROMOTED: 'bg-[#EBF2EF] text-[#24483F] border-[#B8CFC6]',
  PENDING: 'bg-[#FBF5E6] text-[#805B10] border-[#E8D29B]',
  RESCHEDULE_REQUESTED: 'bg-[#FBF5E6] text-[#805B10] border-[#E8D29B]',
  NO_ANSWER: 'bg-[#FBF5E6] text-[#805B10] border-[#E8D29B]',
  WAITING: 'bg-[#EFE9DC] text-[#4E5651] border-[#D4CCB9]',
  CANCELLED: 'bg-[#EFE9DC] text-[#4E5651] border-[#D4CCB9]',
  ESCALATED: 'bg-[#FBF0EC] text-[#A44425] border-[#E7B5A5]',
  URGENT: 'bg-[#C65D3A] text-white border-[#C65D3A]',
  DO_NOT_CALL: 'bg-[#EFE9DC] text-[#252B27] border-[#C9C0AC]',
  FAILED: 'bg-[#FBF0EC] text-[#A44425] border-[#E7B5A5]',
  CALL_RESPONSE: 'bg-[#EFE9DC] text-[#252B27] border-[#D4CCB9]',
  DETAILS_EXTRACTED: 'bg-[#EFE9DC] text-[#252B27] border-[#D4CCB9]',
  APPOINTMENT_CONFIRMED: 'bg-[#EBF2EF] text-[#24483F] border-[#B8CFC6]',
  SLOT_RELEASED: 'bg-[#FBF5E6] text-[#805B10] border-[#E8D29B]',
  WAITLIST_PROMOTED: 'bg-[#EBF2EF] text-[#24483F] border-[#B8CFC6]',
  HUMAN_ESCALATION: 'bg-[#FBF0EC] text-[#A44425] border-[#E7B5A5]',
};

const FRIENDLY_LABELS: Record<string, string> = {
  SCHEDULED: 'Confirmed',
  CONFIRMED: 'Confirmed',
  PROMOTED: 'Promoted',
  PENDING: 'Awaiting Confirmation',
  RESCHEDULE_REQUESTED: 'Reschedule Requested',
  NO_ANSWER: 'No Answer',
  WAITING: 'Waiting',
  CANCELLED: 'Cancelled',
  ESCALATED: 'Needs Attention',
  URGENT: 'Urgent',
  DO_NOT_CALL: 'Do Not Call',
  FAILED: 'Failed',
  CALL_RESPONSE: 'Call Logged',
  DETAILS_EXTRACTED: 'Details Saved',
  APPOINTMENT_CONFIRMED: 'Visit Confirmed',
  SLOT_RELEASED: 'Slot Freed',
  WAITLIST_PROMOTED: 'Waitlist Promoted',
  HUMAN_ESCALATION: 'Needs Attention',
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const cls = STATUS_STYLES[status] ?? 'bg-[#EFE9DC] text-[#252B27] border-[#D4CCB9]';
  const label = FRIENDLY_LABELS[status] ?? status;
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 text-sm font-medium border rounded-sm whitespace-nowrap ${cls}`}
    >
      {label}
    </span>
  );
}
