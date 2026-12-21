import React, { useEffect, useState } from 'react';
import { Radar, Bookmark, ExternalLink } from 'lucide-react';
import { api } from '../api/client';

export default function OpportunitiesPage() {
  const [items, setItems] = useState([]);
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);
  const [msg, setMsg] = useState('');

  const load = async (bm = bookmarkedOnly) => {
    const res = await api.getOpportunities(bm);
    setItems(res.items || []);
  };

  useEffect(() => {
    load(bookmarkedOnly);
  }, [bookmarkedOnly]);

  const handleToggle = async (item) => {
    try {
      await api.toggleBookmark(item.id, !item.is_bookmarked);
      setMsg('');
      await load(bookmarkedOnly);
    } catch (e) {
      setMsg(`Bookmark update note: ${e.message}`);
    }
  };

  return (
    <div className="grid" style={{ gap: 16 }}>
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 16 }}>
            <Radar size={16} /> Business Opportunity Radar ({items.length})
          </h2>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 3 }}>
            Evidence-grounded service and automation opportunities tailored to SME reconciliation, bookkeeping, and compliance.
          </div>
        </div>
        <button
          className={`btn ${bookmarkedOnly ? 'btn-primary' : ''}`}
          onClick={() => setBookmarkedOnly(!bookmarkedOnly)}
        >
          <Bookmark size={14} /> {bookmarkedOnly ? 'Showing Bookmarked' : 'Show Bookmarked Only'}
        </button>
      </div>

      {msg && <div className="card" style={{ padding: 10, fontSize: 12.5 }}>{msg}</div>}

      {items.length === 0 ? (
        <div className="card" style={{ color: 'var(--text-secondary)' }}>
          No business opportunities stored yet for this view.
        </div>
      ) : (
        <div className="grid grid-2">
          {items.map((o) => (
            <div className="card" key={o.id} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10 }}>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  <span className="badge badge-high mono">Relevance: {o.relevance_score}/100</span>
                  <span className="badge badge-imp">Feasibility: {o.feasibility}</span>
                  <span className="badge badge-mod">Competition: {o.competition_level}</span>
                </div>
                <button
                  className={`btn ${o.is_bookmarked ? 'btn-primary' : ''}`}
                  style={{ padding: '5px 10px', fontSize: 12 }}
                  onClick={() => handleToggle(o)}
                >
                  <Bookmark size={13} /> {o.is_bookmarked ? 'Bookmarked' : 'Bookmark'}
                </button>
              </div>

              <h3 style={{ margin: 0, fontSize: 16 }}>{o.title}</h3>
              <div style={{ fontSize: 13, color: '#cbd5e1' }}><strong>Problem Identified:</strong> {o.problem}</div>
              <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}><strong>Target Customer:</strong> {o.target_customer}</div>
              <div style={{ fontSize: 13, color: '#cbd5e1' }}><strong>Potential Solution:</strong> {o.potential_solution}</div>
              {o.existing_alternatives && (
                <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}><strong>Existing Alternatives:</strong> {o.existing_alternatives}</div>
              )}
              {o.required_technology && (
                <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}><strong>Required Tech:</strong> {o.required_technology}</div>
              )}
              <div style={{ fontSize: 12.5, color: 'var(--accent-cyan)' }}><strong>Demand Evidence:</strong> {o.demand_evidence}</div>

              {(o.source_articles || []).length > 0 && (
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 'auto', paddingTop: 6 }}>
                  {o.source_articles.map((s, idx) => (
                    <a key={idx} href={s.url} target="_blank" rel="noreferrer" className="chip">
                      {s.source || 'Source'} <ExternalLink size={10} />
                    </a>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
