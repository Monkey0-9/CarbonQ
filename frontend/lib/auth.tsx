'use client';

import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import {
  AuthTokenResponse,
  CurrentUser,
  clearSession,
  fetchHealth,
  fetchMe,
  loadStoredAuth,
  login as apiLogin,
  persistSession,
  refreshAccessToken,
  register as apiRegister,
} from './api';

// Access tokens expire after 15 minutes; refresh a few minutes early so an
// open tab never silently loses its session.
const SILENT_REFRESH_MS = 12 * 60 * 1000;

interface AuthContextValue {
  ready: boolean;
  session: AuthTokenResponse | null;
  profile: CurrentUser | null;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, homeRegion: string) => Promise<void>;
  logout: () => void;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<AuthTokenResponse | null>(null);
  const [profile, setProfile] = useState<CurrentUser | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const stored = loadStoredAuth();
    setSession(stored.user);
    setReady(true);
  }, []);

  const refreshProfile = useCallback(async () => {
    try {
      setProfile(await fetchMe());
    } catch {
      setProfile(null);
    }
  }, []);

  useEffect(() => {
    if (!ready) return;
    void refreshProfile();
  }, [ready, session, refreshProfile]);

  useEffect(() => {
    if (!ready || !session) return;
    const timer = window.setInterval(() => {
      void refreshAccessToken().then((next) => {
        if (next) {
          setSession(next);
        } else {
          // Refresh rejected: the credential is dead, so stop pretending the
          // operator is signed in.
          clearSession();
          setSession(null);
          setProfile(null);
        }
      });
    }, SILENT_REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [ready, session]);

  const login = useCallback(async (email: string, password: string) => {
    const result = await apiLogin({ email, password });
    persistSession(result);
    setSession(result);
  }, []);

  const register = useCallback(async (email: string, password: string, homeRegion: string) => {
    const result = await apiRegister({ email, password, home_region: homeRegion });
    persistSession(result);
    setSession(result);
  }, []);

  const logout = useCallback(() => {
    clearSession();
    setSession(null);
    setProfile(null);
  }, []);

  return (
    <AuthContext.Provider value={{ ready, session, profile, login, register, logout, refreshProfile }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}

/**
 * Client-side route gate.
 *
 * Development tolerates anonymous access (the backend does the same). In every
 * other environment a bearer token is mandatory, so an unauthenticated visitor
 * is redirected to /login instead of seeing empty dashboards.
 */
export function AuthGate({ children }: { children: React.ReactNode }) {
  const { ready, session } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [checkedEnv, setCheckedEnv] = useState(false);

  useEffect(() => {
    if (!ready || session || checkedEnv) return;
    let cancelled = false;
    fetchHealth()
      .then((health) => {
        if (cancelled) return;
        setCheckedEnv(true);
        if (health.environment !== 'development' && pathname !== '/login') {
          router.replace('/login');
        }
      })
      .catch(() => {
        // Backend unreachable: let the page render its own connection error
        // rather than bouncing the operator into an unreachable login form.
        if (!cancelled) setCheckedEnv(true);
      });
    return () => {
      cancelled = true;
    };
  }, [ready, session, checkedEnv, pathname, router]);

  if (!ready) {
    return (
      <div style={{ padding: '48px', fontSize: '13px', color: 'var(--text-secondary)' }}>
        Initialising secure session…
      </div>
    );
  }
  return <>{children}</>;
}
