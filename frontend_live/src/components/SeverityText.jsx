import { AlertOctagon, AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react';

export function SeverityText({ severity, score, showIcon = true }) {
  const config = {
    Unknown: { textClass: 'text-slate-500', Icon: AlertOctagon },
    'No detection': { textClass: 'text-slate-500', Icon: CheckCircle2 },
    High: { textClass: 'text-orange-700', Icon: ShieldAlert },
    Medium: { textClass: 'text-amber-700', Icon: AlertTriangle },
    Low: { textClass: 'text-emerald-700', Icon: CheckCircle2 },
  };

  const { textClass, Icon } = config[severity] || config.Unknown;

  return (
    <span className={`inline-flex items-center gap-1.5 font-medium whitespace-nowrap ${textClass}`}>
      {showIcon && <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />}
      <span>{severity}</span>
      {typeof score === 'number' && (
        <span className="font-mono text-xs text-slate-500 tabular-nums">({score})</span>
      )}
    </span>
  );
}
