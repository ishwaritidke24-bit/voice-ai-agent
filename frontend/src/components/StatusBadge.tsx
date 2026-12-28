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
  DO_NOT_CALL: 'bg-red-50 text-red-900 border-red-200',
  FAILED: 'bg-red-100 text-red-900 border-red-300',
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const cls = STATUS_STYLES[status] ?? 'bg-stone-100 text-stone-700 border-stone-300';
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 text-xs font-medium font-mono border rounded ${cls}`}
    >
      {status}
    </span>
  );
}
