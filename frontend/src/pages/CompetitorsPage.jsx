import React, { useEffect, useState } from 'react';
import { Building2, ExternalLink } from 'lucide-react';
import { api } from '../api/client';
import { fmtDate } from '../components/Badges';

export default function CompetitorsPage() {
  const [competitors, setCompetitors] = useState([]);
  const [updates, setUpdates] = useState([]);
  const [selected, setSelected] = useState(null);
  const [catFilter, setCatFilter] = useState('all');

  useEffect(() => {
    (async () => {
      const res = await api.getCompetitors();
      const comps = res.competitors || [];
      setCompetitors(comps);
      setUpdates(res.updates || []);
      if (comps.length > 0) setSelected(comps[0]);
    })();
  }, []);

  const filteredComps = competitors.filter((c) => catFilter === 'all' || c.category === catFilter);
  const selectedUpdates = selected ? updates.filter((u) => u.competitor_id === selected.id) : [];

  return (
    <div className="grid" style={{ gap: 18 }}>
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 16 }}>
            <Building2 size={16} /> Competitor Intelligence ({competitors.length} Tracked Companies)
          </h2>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 3 }}>
            Accounting software, service providers, and close automation leaders. Pricing &amp; features reflect verified linked disclosures only.
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {['all', 'Accounting Software', 'Accounting Service Provider', 'Financial Automation'].map((cat) => (
            <button key={cat} className={`btn ${catFilter === cat ? 'btn-primary' : ''}`} onClick={() => setCatFilter(cat)}>
              {cat === 'all' ? 'All Segments' : cat}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-3" style={{ alignItems: 'start' }}>
        <div className="card" style={{ maxHeight: '72vh', overflowY: 'auto' }}>
          <h3 className="card-title" style={{ marginBottom: 10 }}>Company Profiles</h3>
          <div className="grid" style={{ gap: 8 }}>
            {filteredComps.map((c) => {
              const cnt = updates.filter((u) => u.competitor_id === c.id).length;
              const active = selected?.id === c.id;
              return (
                <button
                  key={c.id}
                  onClick={() => setSelected(c)}
                  style={{
                    textAlign: 'left',
                    padding: '10px 12px',
                    borderRadius: 10,
                    cursor: 'pointer',
                    border: active ? '1px solid var(--accent-cyan)' : '1px solid var(--border-subtle)',
                    background: active ? 'rgba(34,211,238,0.08)' : 'var(--bg-secondary)',
                    color: 'var(--text-primary)',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <strong>{c.company_name}</strong>
                    <span className="chip mono">{cnt} updates</span>
                  </div>
                  <div style={{ fontSize: 11.5, color: 'var(--text-secondary)', marginTop: 3 }}>{c.category}</div>
                </button>
              );
            })}
          </div>
        </div>

        <div className="card" style={{ gridColumn: 'span 2' }}>
          {!selected ? (
            <div>Select a competitor profile.</div>
          ) : (
            <div className="grid" style={{ gap: 14 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
                <div>
                  <h2 style={{ margin: 0 }}>{selected.company_name}</h2>
                  <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', marginTop: 4 }}>{selected.category}</div>
                </div>
                {selected.website && (
                  <a href={selected.website} target="_blank" rel="noreferrer" className="btn">
                    Official Site <ExternalLink size={13} />
                  </a>
                )}
              </div>

              <div className="item-card">
                <div style={{ fontSize: 13.5, color: '#cbd5e1' }}>{selected.description}</div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                  <strong>Pricing &amp; Feature Verification:</strong> {selected.verified_pricing_notes || 'Verified only from official linked disclosures.'}
                </div>
              </div>

              <h3 className="card-title">Detected Product, Pricing &amp; Strategic Changes ({selectedUpdates.length})</h3>
              {selectedUpdates.length === 0 ? (
                <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                  No updates detected yet for {selected.company_name}. Workflow B checks competitor feeds twice daily.
                </div>
              ) : (
                <div className="grid" style={{ gap: 10 }}>
                  {selectedUpdates.map((u) => (
                    <div className="item-card" key={u.id}>
                      <div className="meta-row">
                        <span className="badge badge-imp">{u.update_type}</span>
                        <span>Detected {fmtDate(u.detected_at)}</span>
                        {u.source_url && (
                          <a href={u.source_url} target="_blank" rel="noreferrer">
                            Source <ExternalLink size={11} />
                          </a>
                        )}
                      </div>
                      <div style={{ fontWeight: 600, fontSize: 14 }}>{u.description}</div>
                      {u.what_changed && <div style={{ fontSize: 12.5, color: '#cbd5e1' }}><strong>What changed:</strong> {u.what_changed}</div>}
                      {u.competitive_advantage && <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}><strong>Advantage:</strong> {u.competitive_advantage}</div>}
                      {u.differentiation_opportunity && (
                        <div style={{ fontSize: 12.5, color: 'var(--accent-cyan)' }}>
                          <strong>How We Differentiate:</strong> {u.differentiation_opportunity}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Competitor Comparison Matrix */}
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Competitor Comparison Overview</h3>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Company</th>
                <th>Segment</th>
                <th>Primary Focus</th>
                <th>Tracked Updates</th>
              </tr>
            </thead>
            <tbody>
              {competitors.map((c) => (
                <tr key={c.id}>
                  <td><strong>{c.company_name}</strong></td>
                  <td>{c.category}</td>
                  <td style={{ color: 'var(--text-secondary)', fontSize: 12.5 }}>{c.description}</td>
                  <td className="mono">{updates.filter((u) => u.competitor_id === c.id).length}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
