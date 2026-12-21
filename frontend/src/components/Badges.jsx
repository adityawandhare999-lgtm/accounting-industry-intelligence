import React from 'react';

export function ScoreBadge({ score }) {
  const val = Number(score ?? 0);
  const cls =
    val >= 80
      ? 'badge badge-crit'
      : val >= 60
        ? 'badge badge-imp'
        : val >= 40
          ? 'badge badge-mod'
          : 'badge badge-low';
  const tier = val >= 80 ? 'Critical' : val >= 60 ? 'Important' : val >= 40 ? 'Moderate' : 'Low';
  return (
    <span className={`${cls} mono`}>
      {val}/100 · {tier}
    </span>
  );
}

export function RelevanceBadge({ level }) {
  const l = (level || '').toLowerCase();
  const cls = l.includes('high') ? 'badge badge-high' : l.includes('mod') ? 'badge badge-imp' : 'badge badge-low';
  return <span className={cls}>{level || 'Moderately relevant'}</span>;
}

export function VerifiedBadge({ status }) {
  const s = (status || '').toLowerCase();
  const cls = s.includes('official') ? 'badge badge-high' : s.includes('proposal') ? 'badge badge-mod' : 'badge badge-low';
  return <span className={cls}>{status || 'News Report'}</span>;
}

export function fmtDate(iso) {
  if (!iso) return 'N/A';
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}
