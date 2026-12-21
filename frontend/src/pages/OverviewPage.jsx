import React from 'react';
import { ExternalLink, TrendingUp, Briefcase, ShieldCheck, Layers } from 'lucide-react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip } from 'recharts';
import { ScoreBadge, RelevanceBadge, fmtDate } from '../components/Badges';

export default function OverviewPage({ overview, onNavigate }) {
  if (!overview) return <div className="card">Loading accounting industry intelligence...</div>;
  const t = overview.totals || {};
  const cats = (overview.category_distribution || []).map((c) => ({
    name: c.category.replace(' Intelligence', '').replace(' and ', ' & '),
    count: c.count,
  }));

  return (
    <div className="grid" style={{ gap: 18 }}>
      <div className="grid grid-5">
        <div className="card">
          <div className="kpi-label">Developments Monitored</div>
          <div className="kpi-value mono">{t.articles_monitored ?? 0}</div>
          <div className="kpi-sub">Sources enabled: {t.sources_enabled ?? 0}</div>
        </div>
        <div className="card">
          <div className="kpi-label">Important Today</div>
          <div className="kpi-value mono">{t.important_today ?? 0}</div>
          <div className="kpi-sub">Alerts pushed: {t.alerts_sent ?? 0}</div>
        </div>
        <div className="card">
          <div className="kpi-label">Competitor Updates</div>
          <div className="kpi-value mono">{t.competitor_updates ?? 0}</div>
          <div className="kpi-sub">15 companies tracked</div>
        </div>
        <div className="card">
          <div className="kpi-label">Regulatory Updates</div>
          <div className="kpi-value mono">{t.regulatory_updates ?? 0}</div>
          <div className="kpi-sub">GST · CBIC · MCA · RBI · ICAI</div>
        </div>
        <div className="card">
          <div className="kpi-label">AI Opportunities</div>
          <div className="kpi-value mono">{t.opportunities_detected ?? 0}</div>
          <div className="kpi-sub">Reports generated: {t.reports_generated ?? 0}</div>
        </div>
      </div>

      <div className="grid grid-3" style={{ alignItems: 'start' }}>
        <div className="card" style={{ gridColumn: 'span 2' }}>
          <div className="card-header">
            <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
              <TrendingUp size={15} /> Latest High-Priority Industry Developments
            </h2>
            <button className="btn" onClick={() => onNavigate('news')}>
              Explore All News
            </button>
          </div>
          {(overview.latest_developments || []).length === 0 ? (
            <div style={{ color: 'var(--text-secondary)', fontSize: 13.5 }}>
              No industry intelligence collected yet. Configure GitHub Secrets & run Workflow A or run a one-shot cloud job.
            </div>
          ) : (
            <div className="grid" style={{ gap: 12 }}>
              {overview.latest_developments.map((item) => (
                <div className="item-card" key={item.id}>
                  <div className="meta-row">
                    <ScoreBadge score={item.importance_score} />
                    <RelevanceBadge level={item.relevance_level} />
                    <span className="chip">{item.category}</span>
                    <span className="chip">{item.country}</span>
                    <span>{item.source} · {fmtDate(item.published_at)}</span>
                  </div>
                  <div style={{ fontSize: 14.5, fontWeight: 600 }}>
                    <a href={item.url} target="_blank" rel="noreferrer" style={{ color: 'var(--text-primary)' }}>
                      {item.title} <ExternalLink size={12} />
                    </a>
                  </div>
                  <div style={{ fontSize: 13, color: '#cbd5e1', lineHeight: 1.5 }}>
                    {item.ai_summary || item.content_summary}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="grid" style={{ gap: 16 }}>
          <div className="card">
            <div className="card-header">
              <h3 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                <Layers size={15} /> Industry Trend Breakdown
              </h3>
            </div>
            <div style={{ height: 240 }}>
              {cats.length === 0 ? (
                <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>No category data yet.</div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={cats} layout="vertical" margin={{ left: 10, right: 16 }}>
                    <XAxis type="number" stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                    <YAxis type="category" dataKey="name" stroke="#94a3b8" fontSize={10.5} width={115} />
                    <Tooltip contentStyle={{ background: '#101724', border: '1px solid #334155', borderRadius: 8 }} />
                    <Bar dataKey="count" fill="#6366f1" radius={[0, 5, 5, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h3 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                <Briefcase size={15} /> Top Business Opportunities
              </h3>
              <button className="btn" style={{ padding: '4px 9px', fontSize: 11.5 }} onClick={() => onNavigate('opportunities')}>
                Radar
              </button>
            </div>
            <div className="grid" style={{ gap: 8 }}>
              {(overview.top_opportunities || []).length === 0 ? (
                <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>Opportunities populate automatically as SME & automation data arrives.</div>
              ) : (
                overview.top_opportunities.map((o) => (
                  <div className="item-card" key={o.id} style={{ padding: 11 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                      <strong style={{ fontSize: 12.5 }}>{o.title}</strong>
                      <span className="badge badge-high mono">{o.relevance_score}/100</span>
                    </div>
                    <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{o.target_customer}</div>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h3 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                <ShieldCheck size={15} /> Latest Indian Regulatory
              </h3>
              <button className="btn" style={{ padding: '4px 9px', fontSize: 11.5 }} onClick={() => onNavigate('regulatory')}>
                All
              </button>
            </div>
            <div className="grid" style={{ gap: 8 }}>
              {(overview.latest_regulatory_updates || []).length === 0 ? (
                <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>No regulatory items yet.</div>
              ) : (
                overview.latest_regulatory_updates.map((r) => (
                  <div className="item-card" key={r.id} style={{ padding: 10 }}>
                    <div style={{ fontSize: 11, color: 'var(--accent-cyan)' }}>{r.authority} · {r.verified_status}</div>
                    <div style={{ fontSize: 12.5, fontWeight: 600 }}>
                      <a href={r.official_url} target="_blank" rel="noreferrer">{r.title}</a>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
