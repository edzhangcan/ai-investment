import React from 'react';
import { DataProvenance } from '../types';
import { CheckCircle2, Clock, AlertTriangle, ShieldAlert } from 'lucide-react';

interface ProvenanceBadgeProps {
  provenance?: DataProvenance | null;
  compact?: boolean;
  className?: string;
}

export const ProvenanceBadge: React.FC<ProvenanceBadgeProps> = ({
  provenance,
  compact = false,
  className = ''
}) => {
  if (!provenance || !provenance.source_mode) {
    return null;
  }

  const mode = provenance.source_mode.toUpperCase();
  const provider = provenance.provider || 'Live Feed';
  const warning = provenance.warning_banner;

  if (mode === 'LIVE') {
    return (
      <span
        title={`Live feed verified via ${provider}${provenance.fetched_at ? ` as of ${provenance.fetched_at}` : ''}`}
        className={`prism-badge-positive inline-flex items-center gap-1.5 text-xs ${className}`}
      >
        <span aria-hidden="true">●</span>
        <CheckCircle2 className="w-3 h-3 shrink-0" />
        <span>{compact ? 'LIVE' : `LIVE · ${provider}`}</span>
      </span>
    );
  }

  if (mode === 'CACHED') {
    const staleness = provenance.staleness_seconds
      ? `${Math.round(provenance.staleness_seconds / 60)}m ago`
      : '';
    return (
      <span
        title={`Cached data from ${provider}${staleness ? ` (${staleness})` : ''}`}
        className={`prism-badge-warning inline-flex items-center gap-1.5 text-xs ${className}`}
      >
        <Clock className="w-3 h-3 shrink-0" />
        <span>{compact ? 'CACHED' : `CACHED · ${provider}${staleness ? ` (${staleness})` : ''}`}</span>
      </span>
    );
  }

  // SIMULATED_FALLBACK or other synthetic modes
  return (
    <span
      title={warning || 'Simulated synthetic fallback data. Ground-truth filing verification recommended.'}
      className={`prism-badge-brand inline-flex items-center gap-1.5 text-xs cursor-help ${className}`}
    >
      <AlertTriangle className="w-3 h-3 shrink-0" />
      <span>{compact ? 'FALLBACK' : 'SIMULATED FALLBACK'}</span>
    </span>
  );
};
