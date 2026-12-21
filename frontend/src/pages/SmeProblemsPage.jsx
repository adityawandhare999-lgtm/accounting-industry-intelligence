import React, { useEffect, useState } from 'react';
import { AlertCircle, ExternalLink } from 'lucide-react';
import { api } from '../api/client';
import { fmtDate } from '../components/Badges';

export default function SmeProblemsPage() {
  const [clusters, setClusters] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const res = await api.getSmeProblems();
        setClusters(res.clusters || []);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <div className="card">Loading SME problem clusters...</div>;

  return (
    <div className="grid" style={{ gap: 16 }}>
      <div className="card">
        <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 16 }}>
          <AlertCircle size={16} /> SME Problem Intelligence &amp; Pain-Point Frequency
        </h2>
        <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', marginTop: 4 }}>
          Groups recurring operational complaints across bank/UPI reconciliation, partial payments, marketplace settlements, stock valuation, and manual bookkeeping.
        </div>
      </div>

      <div className="grid grid-2">
        {clusters.map((c) => (
          <div className="card" key={c.theme}>
            <div className="card-header">
              <h3 className="card-title">{c.theme}</h3>
              <span className={`badge ${c.frequency > 0 ? 'badge-crit' : 'badge-low'} mono`}>
                {c.frequency} mentions
              </span>
            </div>
            {(c.items || []).length === 0 ? (
              <div style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
                No matching complaints captured yet for this pain-point theme.
              </div>
            ) : (
              <div className="grid" style={{ gap: 8 }}>
                {c.items.map((item) => (
                  <div className="item-card" key={item.id} style={{ padding: 11 }}>
                    <div style={{ fontSize: 13, fontWeight: 600 }}>
                      <a href={item.url} target="_blank" rel="noreferrer">
                        {item.title} <ExternalLink size={11} />
                      </a>
                    </div>
                    <div style={{ fontSize: 11.5, color: 'var(--text-secondary)' }}>
                      {item.source} · {item.country} · {fmtDate(item.published_at)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
