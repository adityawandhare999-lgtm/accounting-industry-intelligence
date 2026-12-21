import React, { useEffect, useState } from 'react';
import { Settings, CheckCircle2, Cloud } from 'lucide-react';
import { api } from '../api/client';
import { fmtDate } from '../components/Badges';

const ALL_CATEGORIES = [
  'Accounting Industry Intelligence',
  'AI and Accounting Automation',
  'Competitor Intelligence',
  'SME Problems and Market Gaps',
  'Indian Regulatory Intelligence',
  'Startup and Investment Intelligence',
  'Accounting Employment Intelligence',
  'Business Opportunity Radar',
];

export default function SettingsPage() {
  const [form, setForm] = useState(null);
  const [sources, setSources] = useState([]);
  const [logs, setLogs] = useState([]);
  const [quotas, setQuotas] = useState([]);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState('');

  const load = async () => {
    const res = await api.getSettings();
    setForm(res.settings);
    setSources(res.sources || []);
    setLogs(res.logs || []);
    setQuotas(res.api_quotas || []);
  };

  useEffect(() => {
    load();
  }, []);

  if (!form) return <div className="card">Loading configuration...</div>;

  const toggleCategory = (cat) => {
    const cur = form.enabled_categories || [];
    const next = cur.includes(cat) ? cur.filter((c) => c !== cat) : [...cur, cat];
    if (next.length > 0) setForm({ ...form, enabled_categories: next });
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMsg('');
    try {
      const res = await api.updateSettings({
        alert_critical_threshold: Number(form.alert_critical_threshold),
        alert_important_threshold: Number(form.alert_important_threshold),
        alert_moderate_threshold: Number(form.alert_moderate_threshold),
        enabled_categories: form.enabled_categories,
        tracked_competitors: typeof form.tracked_competitors === 'string'
          ? form.tracked_competitors.split(',').map((s) => s.trim()).filter(Boolean)
          : form.tracked_competitors,
        geographic_scope: form.geographic_scope,
        ai_provider: form.ai_provider,
        ai_model: form.ai_model,
        daily_report_time_ist: form.daily_report_time_ist,
        weekly_report_day: form.weekly_report_day,
        weekly_report_time_ist: form.weekly_report_time_ist,
        industry_poll_minutes: Number(form.industry_poll_minutes),
      });
      setForm(res.settings);
      setMsg('Settings saved to database. GitHub Actions cloud workflows read these preferences on next run.');
    } catch (err) {
      setMsg(`Save note: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="grid" style={{ gap: 18 }}>
      <form className="card" onSubmit={handleSave}>
        <div className="card-header">
          <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 16 }}>
            <Settings size={16} /> Intelligence &amp; Cloud Schedule Settings
          </h2>
          <button className="btn btn-primary" type="submit" disabled={saving}>
            <CheckCircle2 size={14} /> {saving ? 'Saving...' : 'Save Settings'}
          </button>
        </div>

        {msg && <div style={{ padding: 10, borderRadius: 8, background: 'rgba(16,185,129,0.14)', marginBottom: 14, fontSize: 13 }}>{msg}</div>}

        <div className="item-card" style={{ marginBottom: 14, background: 'rgba(99,102,241,0.08)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
            <Cloud size={15} color="#a5b4fc" />
            <span>
              <strong>Security Architecture:</strong> Private credentials (<code>GEMINI_API_KEY</code>, <code>NTFY_TOPIC</code>, <code>SUPABASE_SERVICE_ROLE_KEY</code>) are stored exclusively in GitHub Secrets and never exposed to this frontend.
            </span>
          </div>
        </div>

        <div className="grid grid-2" style={{ gap: 14 }}>
          <div className="item-card">
            <strong>Notification Thresholds (0–100)</strong>
            <div className="grid grid-3" style={{ gap: 8 }}>
              <div>
                <label className="field-label">Critical</label>
                <input type="number" className="input mono" value={form.alert_critical_threshold} onChange={(e) => setForm({ ...form, alert_critical_threshold: e.target.value })} />
              </div>
              <div>
                <label className="field-label">Important</label>
                <input type="number" className="input mono" value={form.alert_important_threshold} onChange={(e) => setForm({ ...form, alert_important_threshold: e.target.value })} />
              </div>
              <div>
                <label className="field-label">Moderate</label>
                <input type="number" className="input mono" value={form.alert_moderate_threshold} onChange={(e) => setForm({ ...form, alert_moderate_threshold: e.target.value })} />
              </div>
            </div>
          </div>

          <div className="item-card">
            <strong>AI Engine &amp; Geographic Scope</strong>
            <div className="grid grid-3" style={{ gap: 8 }}>
              <div>
                <label className="field-label">AI Provider</label>
                <select className="select" value={form.ai_provider} onChange={(e) => setForm({ ...form, ai_provider: e.target.value })}>
                  <option value="gemini">Gemini (Free Tier)</option>
                  <option value="rule_based">Rule-Based Fallback</option>
                  <option value="groq">Groq</option>
                  <option value="openrouter">OpenRouter</option>
                </select>
              </div>
              <div>
                <label className="field-label">Model</label>
                <input className="input mono" value={form.ai_model || ''} onChange={(e) => setForm({ ...form, ai_model: e.target.value })} />
              </div>
              <div>
                <label className="field-label">Geographic Scope</label>
                <input className="input" value={form.geographic_scope || ''} onChange={(e) => setForm({ ...form, geographic_scope: e.target.value })} />
              </div>
            </div>
          </div>

          <div className="item-card">
            <strong>Report Timings &amp; Frequency (IST)</strong>
            <div className="grid grid-3" style={{ gap: 8 }}>
              <div>
                <label className="field-label">Monitoring Poll (min)</label>
                <input type="number" className="input mono" value={form.industry_poll_minutes} onChange={(e) => setForm({ ...form, industry_poll_minutes: e.target.value })} />
              </div>
              <div>
                <label className="field-label">Daily Report (IST)</label>
                <input type="time" className="input mono" value={form.daily_report_time_ist} onChange={(e) => setForm({ ...form, daily_report_time_ist: e.target.value })} />
              </div>
              <div>
                <label className="field-label">Weekly Day</label>
                <select className="select" value={form.weekly_report_day} onChange={(e) => setForm({ ...form, weekly_report_day: e.target.value })}>
                  {['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'].map((d) => <option key={d} value={d}>{d.toUpperCase()}</option>)}
                </select>
              </div>
            </div>
          </div>

          <div className="item-card">
            <strong>Tracked Competitor List (comma-separated)</strong>
            <textarea
              className="input"
              rows={2}
              value={Array.isArray(form.tracked_competitors) ? form.tracked_competitors.join(', ') : form.tracked_competitors || ''}
              onChange={(e) => setForm({ ...form, tracked_competitors: e.target.value })}
            />
          </div>
        </div>

        <div style={{ marginTop: 14 }}>
          <label className="field-label">Active Monitoring Categories</label>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {ALL_CATEGORIES.map((cat) => {
              const active = (form.enabled_categories || []).includes(cat);
              return (
                <button
                  type="button"
                  key={cat}
                  className={`btn ${active ? 'btn-primary' : ''}`}
                  style={{ fontSize: 12, padding: '6px 10px' }}
                  onClick={() => toggleCategory(cat)}
                >
                  {cat}
                </button>
              );
            })}
          </div>
        </div>
      </form>

      {/* Source Registry & Cloud Logs */}
      <div className="grid grid-2">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Source Registry Health ({sources.length})</h3>
          </div>
          <div className="table-wrap" style={{ maxHeight: 300, overflowY: 'auto' }}>
            <table>
              <thead>
                <tr><th>Source</th><th>Type</th><th>Interval</th><th>Failures</th></tr>
              </thead>
              <tbody>
                {sources.map((s) => (
                  <tr key={s.source_name}>
                    <td>{s.source_name}</td>
                    <td className="mono" style={{ fontSize: 11.5 }}>{s.source_type}</td>
                    <td className="mono">{s.polling_interval}m</td>
                    <td>
                      <span className={`badge ${s.consecutive_failures > 0 ? 'badge-mod' : 'badge-high'} mono`}>
                        {s.consecutive_failures}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Cloud Execution Logs &amp; API Quotas</h3>
          </div>
          {quotas.length > 0 && (
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 10 }}>
              {quotas.map((q) => (
                <span key={q.provider} className="chip mono">
                  {q.provider}: {q.requests_today} req / {q.failures_today} err
                </span>
              ))}
            </div>
          )}
          <div className="grid" style={{ gap: 8, maxHeight: 260, overflowY: 'auto' }}>
            {logs.map((l) => (
              <div className="item-card" key={l.id} style={{ padding: 10 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11.5 }}>
                  <span className="chip mono">{l.component} · {l.status}</span>
                  <span style={{ color: 'var(--text-muted)' }}>{fmtDate(l.timestamp)}</span>
                </div>
                <div style={{ fontSize: 12.5, color: '#cbd5e1' }}>{l.error_message}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
