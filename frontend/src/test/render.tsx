import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider, SESSION_KEY } from '../components/AuthProvider';
import type { UserRead } from '../types/api';
import { ROUTER_FUTURE } from '../utils/routes';

export const STUDENT: UserRead = {
  id: 4,
  username: 'student01',
  name: '가상 학생 01',
  role: 'STUDENT',
};
export const INSTRUCTOR: UserRead = {
  id: 2,
  username: 'prof01',
  name: '가상 교수 01',
  role: 'INSTRUCTOR',
};
export const ADMIN: UserRead = { id: 1, username: 'admin01', name: '가상 관리자', role: 'ADMIN' };

type Handler = (init: RequestInit | undefined) => Response | Promise<Response>;

export function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

export function apiError(status: number, code: string, message: string): Response {
  return json({ error: { code, message, detail: null } }, status);
}

/** "METHOD /path" 키로 응답을 정하는 fetch 대역. 정하지 않은 요청은 404입니다. */
export function mockApi(routes: Record<string, Handler>) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), 'http://localhost');
    const key = `${init?.method ?? 'GET'} ${url.pathname}`;
    const handler = routes[key];
    return Promise.resolve(
      handler ? handler(init) : apiError(404, 'NOT_FOUND', `없는 경로: ${key}`),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

/** 로그인 상태를 sessionStorage에 미리 넣습니다. */
export function signIn(user: UserRead): void {
  sessionStorage.setItem(
    SESSION_KEY,
    JSON.stringify({ token: 'test-token', user, expiresAt: Date.now() + 3_600_000 }),
  );
}

export function renderApp(route: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={[route]} future={ROUTER_FUTURE}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}
