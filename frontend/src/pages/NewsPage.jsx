import React, { useEffect, useState } from 'react';
import { ExternalLink, Filter } from 'lucide-react';
import { api } from '../api/client';
import { ScoreBadge, RelevanceBadge, fmtDate } from '../components/Badges';

export default function NewsPage() {
  const [items, setItems] = useState([]);
  const [facets, setFacets] = useState({ categories: [], countries: [], sources: [], companies: [] });
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({
    category: 'all',
    country: 'all',
    company: 'all',
    source: 'all',
    date_from: '',
    date_to: '',
    min_importance: 0,
    relevance: 'all',
    search: '',
  });

  const load = async (f = filters) => {
    setLoading(true);
    try {
      const res = await api.getArticles(f);
      setItems(res.items || []);
      if (res.facets) setFacets(res.facets);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(filters);
  }, []);

  const update = (k, v) => {
    const next = { ...filters, [k]: v };
    setFilters(next);
    load(next);
  };

  return (
    <div className="card">
      <div className="card-header">
        <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
          <Filter size={15} /> Global Accounting Industry News ({items.length})
        </h2>
        <button
          className="btn"
          onClick={() => {
            const reset = {
              category: 'all',
              country: 'all',
              company: 'all',
              source: 'all',
              date_from: '',
              date_to: '',
              min_importance: 0,
              relevance: 'all',
              search: '',
            };
            setFilters(reset);
            load(reset);
          }}
        >
          Reset Filters
        </button>
      </div>

      <div className="filters-bar">
        <div>
          <label className="field-label">Search</label>
          <input className="input" placeholder="Search keyword..." value={filters.search} onChange={(e) => update('search', e.target.value)} />
        </div>
        <div>
          <label className="field-label">Category</label>
          <select className="select" value={filters.category} onChange={(e) => update('category', e.target.value)}>
            <option value="all">All Categories</option>
            {(facets.categories || []).map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label className="field-label">Country</label>
          <select className="select" value={filters.country} onChange={(e) => update('country', e.target.value)}>
            <option value="all">All Countries</option>
            {(facets.countries || []).map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label className="field-label">Company</label>
          <select className="select" value={filters.company} onChange={(e) => update('company', e.target.value)}>
            <option value="all">All Companies</option>
            {(facets.companies || []).map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label className="field-label">Source</label>
          <select className="select" value={filters.source} onChange={(e) => update('source', e.target.value)}>
            <option value="all">All Sources</option>
            {(facets.sources || []).map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <div>
          <label className="field-label">Relevance</label>
          <select className="select" value={filters.relevance} onChange={(e) => update('relevance', e.target.value)}>
            <option value="all">All Relevance</option>
            <option value="Highly relevant">Highly relevant</option>
            <option value="Moderately relevant">Moderately relevant</option>
            <option value="Low relevance">Low relevance</option>
          </select>
        </div>
        <div>
          <label className="field-label">Min Importance</label>
          <select className="select" value={filters.min_importance} onChange={(e) => update('min_importance', Number(e.target.value))}>
            <option value={0}>All (0+)</option>
            <option value={40}>Moderate+ (40+)</option>
            <option value={60}>Important+ (60+)</option>
            <option value={80}>Critical (80+)</option>
          </select>
        </div>
        <div>
          <label className="field-label">From Date</label>
          <input type="date" className="input" value={filters.date_from} onChange={(e) => update('date_from', e.target.value)} />
        </div>
        <div>
          <label className="field-label">To Date</label>
          <input type="date" className="input" value={filters.date_to} onChange={(e) => update('date_to', e.target.value)} />
        </div>
      </div>

      {loading ? (
        <div style={{ color: 'var(--text-secondary)' }}>Loading industry news...</div>
      ) : items.length === 0 ? (
        <div style={{ color: 'var(--text-secondary)' }}>No articles match the selected filters.</div>
      ) : (
        <div className="grid" style={{ gap: 12 }}>
          {items.map((item) => (
            <div className="item-card" key={item.id}>
              <div className="meta-row">
                <ScoreBadge score={item.importance_score} />
                <RelevanceBadge level={item.relevance_level} />
                <span className="chip">{item.category}</span>
                <span className="chip">{item.country}</span>
                <strong>{item.source}</strong>
                <span>· {fmtDate(item.published_at)}</span>
              </div>
              <div style={{ fontSize: 15, fontWeight: 600 }}>
                <a href={item.url} target="_blank" rel="noreferrer" style={{ color: 'var(--text-primary)' }}>
                  {item.title} <ExternalLink size={12} />
                </a>
              </div>
              <div style={{ fontSize: 13.5, color: '#cbd5e1', lineHeight: 1.5 }}>
                {item.ai_summary || item.content_summary}
              </div>
              {item.our_business_meaning && (
                <div style={{ fontSize: 12.5, color: 'var(--accent-cyan)' }}>
                  <strong>Business Meaning:</strong> {item.our_business_meaning}
                </div>
              )}
              {(item.company_mentions || []).length > 0 && (
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  {item.company_mentions.map((c) => <span className="chip mono" key={c}>{c}</span>)}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
