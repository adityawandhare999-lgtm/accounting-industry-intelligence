import React, { useState } from 'react';
import { Lock, LogIn } from 'lucide-react';
import { authClient } from '../api/client';

export default function LoginScreen({ onSignedIn }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const session = await authClient.signIn(email.trim(), password);
      if (onSignedIn) onSignedIn(session);
    } catch (err) {
      setError(err.message || 'Sign-in failed. Verify your email and password.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        padding: 20,
      }}
    >
      <form className="card" style={{ maxWidth: 410, width: '100%' }} onSubmit={handleSubmit}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
          <div className="brand-mark mono">
            <Lock size={17} />
          </div>
          <div>
            <h1 style={{ margin: 0, fontSize: 18 }}>Accounting Intelligence</h1>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              Private Cloud Research Dashboard — Sign In Required
            </div>
          </div>
        </div>

        {error && (
          <div
            style={{
              padding: '9px 12px',
              borderRadius: 8,
              marginBottom: 12,
              background: 'rgba(244, 63, 94, 0.16)',
              border: '1px solid rgba(244, 63, 94, 0.35)',
              color: '#fda4af',
              fontSize: 12.5,
            }}
          >
            {error}
          </div>
        )}

        <div className="grid" style={{ gap: 12 }}>
          <div>
            <label className="field-label">Email</label>
            <input
              type="email"
              className="input"
              required
              autoComplete="email"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div>
            <label className="field-label">Password</label>
            <input
              type="password"
              className="input"
              required
              autoComplete="current-password"
              placeholder="Enter password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <button className="btn btn-primary" type="submit" disabled={loading} style={{ marginTop: 4 }}>
            <LogIn size={15} />
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </div>

        <div style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 14, lineHeight: 1.5 }}>
          Protected by Supabase Row Level Security. Unauthenticated visitors cannot view intelligence or change settings.
        </div>
      </form>
    </div>
  );
}
