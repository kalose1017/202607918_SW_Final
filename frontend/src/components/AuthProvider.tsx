import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { login as requestLogin } from '../api/auth';
import { setAuthToken, setUnauthorizedHandler } from '../api/client';
import { AuthContext, type AuthState } from '../hooks/authContext';
import type { UserRead } from '../types/api';

// JWT는 localStorage가 아니라 탭을 닫으면 사라지는 sessionStorage에 둡니다. (코딩 규칙 7.7)
export const SESSION_KEY = 'sw-final.session';

interface StoredSession {
  token: string;
  user: UserRead;
  expiresAt: number;
}

function readSession(): StoredSession | null {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const session = JSON.parse(raw) as StoredSession;
    if (typeof session.token !== 'string' || session.expiresAt <= Date.now()) {
      sessionStorage.removeItem(SESSION_KEY);
      return null;
    }
    return session;
  } catch {
    return null;
  }
}

function writeSession(session: StoredSession | null): void {
  try {
    if (session) sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
    else sessionStorage.removeItem(SESSION_KEY);
  } catch {
    // 저장소를 쓸 수 없는 환경이면 메모리에만 둡니다.
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [session, setSession] = useState<StoredSession | null>(() => {
    const restored = readSession();
    setAuthToken(restored?.token ?? null);
    return restored;
  });

  const logout = useCallback(() => {
    setAuthToken(null);
    writeSession(null);
    setSession(null);
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    return () => setUnauthorizedHandler(null);
  }, [logout]);

  const login = useCallback(async (username: string, password: string) => {
    const result = await requestLogin({ username, password });
    const next: StoredSession = {
      token: result.access_token,
      user: result.user,
      expiresAt: Date.now() + result.expires_in * 1000,
    };
    setAuthToken(next.token);
    writeSession(next);
    setSession(next);
    return result.user;
  }, []);

  const value = useMemo<AuthState>(
    () => ({ user: session?.user ?? null, login, logout }),
    [session, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
