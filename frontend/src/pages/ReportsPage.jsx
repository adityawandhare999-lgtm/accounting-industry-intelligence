import React, { useEffect, useState } from 'react';
import { FileText, Search } from 'lucide-react';
import { api } from '../api/client';
import { fmtDate } from '../components/Badges';

export default function ReportsPage() {
  const [reports, setReports] = useState([]);
  const [selected, setSelected] = useState(null);
  const [typeFilter, setTypeFilter] = useState('all');
  const [search, setSearch] = useState('');

  const load = async (t = typeFilter, s = search) => {
    const res = await api.getReports(t, s);
    const list = res.items || [];
    setReports(list);
    if (list.length > 0 && (!selected || !list.some((x) => x.id === selected.id))) {
      setSelected(list[0]);
    }
  };

  useEffect(() => {
    load(typeFilter, search);
  }, [typeFilter, search]);

  return (
    <div className="grid" style={{ gap: 16 }}>
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 16 }}>
            <FileText size={16} /> Searchable Daily &amp; Weekly Reports
          </h2>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 3 }}>
            Generated automatically in GitHub Actions (Workflow D daily at 20:00 IST; Workflow E weekly on Sundays).
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <div style={{ position: 'relative' }}>
            <input
              className="input"
              style={{ width: 220 }}
              placeholder="Search report contents..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          {['all', 'daily', 'weekly'].map((t) => (
            <button key={t} className={`btn ${typeFilter === t ? 'btn-primary' : ''}`} onClick={() => setTypeFilter(t)}>
              {t.toUpperCase()}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-3" style={{ alignItems: 'start' }}>
        <div className="card">
          <h3 className="card-title" style={{ marginBottom: 10 }}>Historical Archive ({reports.length})</h3>
          {reports.length === 0 ? (
            <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>No reports found.</div>
          ) : (
            <div className="grid" style={{ gap: 8 }}>
              {reports.map((r) => (
                <button
                  key={`${r.report_type}-${r.id}`}
                  onClick={() => setSelected(r)}
                  style={{
                    textAlign: 'left',
                    padding: '10px 12px',
                    borderRadius: 10,
                    cursor: 'pointer',
                    border: selected?.id === r.id ? '1px solid var(--accent-cyan)' : '1px solid var(--border-subtle)',
                    background: 'var(--bg-secondary)',
                    color: 'var(--text-primary)',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                    <span className="badge badge-imp">{String(r.report_type).toUpperCase()}</span>
                    <span className="mono" style={{ fontSize: 11.5 }}>{r.report_date}</span>
                  </div>
                  <div style={{ fontSize: 11.5, color: 'var(--text-secondary)' }}>
                    {r.sent_via_ntfy ? 'Pushed via ntfy' : 'Stored in DB'} · {fmtDate(r.created_at)}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="card" style={{ gridColumn: 'span 2' }}>
          {selected ? (
            <div className="markdown-box">{selected.report_content}</div>
          ) : (
            <div style={{ color: 'var(--text-secondary)' }}>Select a report to view full contents.</div>
          )}
        </div>
      </div>
    </div>
  );
}
