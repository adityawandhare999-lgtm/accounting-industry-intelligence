import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  Newspaper,
  Building2,
  Radar,
  AlertCircle,
  Landmark,
  FileText,
  Settings,
  Cloud,
  LogOut,
} from 'lucide-react';
import { api, authClient, IS_SUPABASE_DIRECT } from './api/client';
import LoginScreen from './components/LoginScreen';
import OverviewPage from './pages/OverviewPage';
import NewsPage from './pages/NewsPage';
import CompetitorsPage from './pages/CompetitorsPage';
import OpportunitiesPage from './pages/OpportunitiesPage';
import SmeProblemsPage from './pages/SmeProblemsPage';
import RegulatoryPage from './pages/RegulatoryPage';
import ReportsPage from './pages/ReportsPage';
import SettingsPage from './pages/SettingsPage';

const NAV = [
  { id: 'overview', label: 'Overview', short: 'Home', icon: LayoutDashboard },
  { id: 'news', label: 'Industry News', short: 'News', icon: Newspaper },
  { id: 'competitors', label: 'Competitor Intelligence', short: 'Rivals', icon: Building2 },
  { id: 'opportunities', label: 'Opportunity Radar', short: 'Radar', icon: Radar },
  { id: 'sme', label: 'SME Problems', short: 'SMEs', icon: AlertCircle },
  { id: 'regulatory', label: 'Regulatory (India)', short: 'Rules', icon: Landmark },
  { id: 'reports', label: 'Daily & Weekly Reports', short: 'Reports', icon: FileText },
  { id: 'settings', label: 'Settings', short: 'Config', icon: Settings },
];

export default function App() {
  const [tab, setTab] = useState('overview');
  const [session, setSession] = useState(null);
  const [authReady, setAuthReady] = useState(!IS_SUPABASE_DIRECT);
  const [overview, setOverview] = useState(null);
  const [errMsg, setErrMsg] = useState('');

  useEffect(() => {
    if (!IS_SUPABASE_DIRECT) return;
    let mounted = true;
    authClient.getSession().then((s) => {
      if (mounted) {
        setSession(s);
        setAuthReady(true);
      }
    });
    const sub = authClient.onAuthStateChange((s) => {
      if (mounted) setSession(s);
    });
    return () => {
      mounted = false;
      sub?.unsubscribe?.();
    };
  }, []);

  useEffect(() => {
    if (!authReady) return;
    if (IS_SUPABASE_DIRECT && !session) return;
    setErrMsg('');
    (async () => {
      try {
        setOverview(await api.getOverview());
      } catch (e) {
        setErrMsg(e.message);
      }
    })();
  }, [authReady, session]);

  if (!authReady) {
    return (
      <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', color: 'var(--text-secondary)' }}>
        Checking session...
      </div>
    );
  }

  if (IS_SUPABASE_DIRECT && !session) {
    return <LoginScreen onSignedIn={setSession} />;
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-box">
          <div className="brand-mark mono">AI</div>
          <div>
            <div style={{ fontSize: 14.5, fontWeight: 700 }}>Accounting Intel</div>
            <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>Cloud Research Dept.</div>
          </div>
        </div>

        {NAV.map(({ id, label, icon: Icon }) => (
          <button key={id} className={`nav-btn ${tab === id ? 'active' : ''}`} onClick={() => setTab(id)}>
            <Icon size={16} />
            <span>{label}</span>
          </button>
        ))}

        <div style={{ marginTop: 'auto', padding: '12px 10px', borderTop: '1px solid var(--border-subtle)', fontSize: 11.5, color: 'var(--text-secondary)', display: 'grid', gap: 8 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <Cloud size={13} color="#22d3ee" />
            <span>{IS_SUPABASE_DIRECT ? 'Supabase Auth Protected' : 'API / Local Mode'}</span>
          </div>
          {IS_SUPABASE_DIRECT && session?.user?.email && (
            <>
              <div style={{ fontSize: 11, wordBreak: 'break-all' }}>{session.user.email}</div>
              <button
                className="btn"
                style={{ padding: '6px 10px', fontSize: 12 }}
                onClick={() => authClient.signOut()}
              >
                <LogOut size={13} /> Sign Out
              </button>
            </>
          )}
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div>
            <h1 style={{ margin: 0, fontSize: 17, fontWeight: 700 }}>
              {NAV.find((n) => n.id === tab)?.label}
            </h1>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              Global Accounting Industry, Reconciliation Automation, Competitors &amp; Indian Compliance
            </div>
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            <span className="badge badge-high">₹0/mo Free-Tier Cloud Stack</span>
            {IS_SUPABASE_DIRECT && session && (
              <button
                className="btn"
                style={{ padding: '5px 10px', fontSize: 12 }}
                onClick={() => authClient.signOut()}
              >
                <LogOut size={13} /> Sign Out
              </button>
            )}
          </div>
        </header>

        <main className="content-wrap">
          {errMsg && (
            <div className="card" style={{ marginBottom: 14, borderColor: 'rgba(244,63,94,0.4)', fontSize: 13 }}>
              Connection notice: {errMsg}
            </div>
          )}

          {tab === 'overview' && <OverviewPage overview={overview} onNavigate={setTab} />}
          {tab === 'news' && <NewsPage />}
          {tab === 'competitors' && <CompetitorsPage />}
          {tab === 'opportunities' && <OpportunitiesPage />}
          {tab === 'sme' && <SmeProblemsPage />}
          {tab === 'regulatory' && <RegulatoryPage />}
          {tab === 'reports' && <ReportsPage />}
          {tab === 'settings' && <SettingsPage />}
        </main>
      </div>

      <nav className="mobile-nav">
        {NAV.map(({ id, short, icon: Icon }) => (
          <button key={id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>
            <Icon size={16} />
            <span>{short}</span>
          </button>
        ))}
      </nav>
    </div>
  );
}
