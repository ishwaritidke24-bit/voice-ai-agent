interface StatusBadgeProps {
  status: string;
}

const STATUS_STYLES: Record<string, string> = {
  SCHEDULED: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  CONFIRMED: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  PROMOTED: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  PENDING: 'bg-amber-50 text-amber-800 border-amber-200',
  RESCHEDULE_REQUESTED: 'bg-amber-50 text-amber-800 border-amber-200',
  NO_ANSWER: 'bg-amber-50 text-amber-900 border-amber-300',
  WAITING: 'bg-stone-100 text-stone-700 border-stone-300',
  CANCELLED: 'bg-stone-100 text-stone-600 border-stone-300',
  ESCALATED: 'bg-red-50 text-red-800 border-red-200',
  URGENT: 'bg-red-100 text-red-900 border-red-300',
  DO_NOT_CALL: 'bg-stone-100 text-stone-800 border-stone-300',
  FAILED: 'bg-red-100 text-red-900 border-red-300',
};

const FRIENDLY_LABELS: Record<string, string> = {
  SCHEDULED: 'Confirmed',
  CONFIRMED: 'Confirmed',
  PROMOTED: 'Promoted',
  PENDING: 'Pending Call',
  RESCHEDULE_REQUESTED: 'Reschedule',
  NO_ANSWER: 'No Answer',
  WAITING: 'Waiting',
  CANCELLED: 'Cancelled',
  ESCALATED: 'Needs Review',
  URGENT: 'Urgent Safety',
  DO_NOT_CALL: 'Do Not Call',
  FAILED: 'Failed',
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const cls = STATUS_STYLES[status] ?? 'bg-stone-100 text-stone-700 border-stone-300';
  const label = FRIENDLY_LABELS[status] ?? status;
  return (
    <span
      className={`inline-flex items-center px-2.5 py-1 text-xs font-medium border rounded ${cls}`}
    >
      {label}
    </span>
  );
}
