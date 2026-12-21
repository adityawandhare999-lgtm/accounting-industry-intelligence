import React, { useEffect, useState } from 'react';
import { Landmark, ExternalLink } from 'lucide-react';
import { api } from '../api/client';
import { VerifiedBadge } from '../components/Badges';

const AUTHORITIES = ['all', 'GST / GSTN', 'CBIC', 'Income Tax India', 'MCA', 'RBI', 'ICAI'];

export default function RegulatoryPage() {
  const [items, setItems] = useState([]);
  const [authority, setAuthority] = useState('all');

  useEffect(() => {
    (async () => {
      const res = await api.getRegulatory(authority);
      setItems(res.items || []);
    })();
  }, [authority]);

  return (
    <div className="grid" style={{ gap: 16 }}>
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 16 }}>
            <Landmark size={16} /> Indian Regulatory Intelligence ({items.length})
          </h2>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 3 }}>
            Distinguishes official GST, CBIC, Income Tax, MCA, RBI &amp; ICAI notifications from commentary. Never constitutes legal/tax advice.
          </div>
        </div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {AUTHORITIES.map((a) => (
            <button key={a} className={`btn ${authority === a ? 'btn-primary' : ''}`} onClick={() => setAuthority(a)}>
              {a === 'all' ? 'All Authorities' : a}
            </button>
          ))}
        </div>
      </div>

      {items.length === 0 ? (
        <div className="card" style={{ color: 'var(--text-secondary)' }}>
          No regulatory updates stored yet for this filter.
        </div>
      ) : (
        <div className="grid" style={{ gap: 12 }}>
          {items.map((r) => (
            <div className="card" key={r.id}>
              <div className="meta-row" style={{ marginBottom: 8 }}>
                <VerifiedBadge status={r.verified_status} />
                <span className="badge badge-imp">{r.authority}</span>
                <span className="chip">Announced: {r.announcement_date || 'N/A'}</span>
                <span className="chip">Effective: {r.effective_date || 'Not specified'}</span>
                {r.affected_business_area && <span className="chip">{r.affected_business_area}</span>}
              </div>
              <h3 style={{ margin: '0 0 8px', fontSize: 15.5 }}>
                <a href={r.official_url} target="_blank" rel="noreferrer" style={{ color: 'var(--text-primary)' }}>
                  {r.title} <ExternalLink size={12} />
                </a>
              </h3>
              <div style={{ fontSize: 13.5, color: '#cbd5e1', lineHeight: 1.55 }}>{r.ai_explanation}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
