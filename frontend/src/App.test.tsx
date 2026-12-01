import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SESSION_KEY } from './components/AuthProvider';
import { apiError, INSTRUCTOR, json, mockApi, renderApp, signIn, STUDENT } from './test/render';

const EMPTY_PAGE = { items: [], total: 0, limit: 100, offset: 0 };

describe('로그인과 라우팅', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('로그인하지 않으면 로그인 화면으로 보냅니다', () => {
    mockApi({});

    renderApp('/assignments');

    expect(screen.getByRole('heading', { name: '로그인' })).toBeInTheDocument();
  });

  it('로그인에 성공하면 토큰을 sessionStorage에 두고 과제 목록으로 이동합니다', async () => {
    const fetchMock = mockApi({
      'POST /api/auth/login': () =>
        json({ access_token: 'jwt-1', token_type: 'bearer', expires_in: 3600, user: STUDENT }),
      'GET /api/courses': () => json([]),
      'GET /api/assignments': () => json(EMPTY_PAGE),
    });
    renderApp('/login');

    await userEvent.type(screen.getByLabelText('아이디'), 'student01');
    await userEvent.type(screen.getByLabelText('비밀번호'), 'password');
    await userEvent.click(screen.getByRole('button', { name: '로그인' }));

    expect(await screen.findByRole('heading', { name: '과제 목록' })).toBeInTheDocument();
    expect(sessionStorage.getItem(SESSION_KEY)).toContain('jwt-1');
    expect(localStorage.length).toBe(0);
    const listCall = fetchMock.mock.calls.find(([url]) => String(url).includes('/api/assignments'));
    expect((listCall?.[1]?.headers as Headers).get('Authorization')).toBe('Bearer jwt-1');
  });

  it('로그인에 실패하면 서버 문구를 보여 줍니다', async () => {
    mockApi({
      'POST /api/auth/login': () =>
        apiError(401, 'LOGIN_FAILED', '아이디 또는 비밀번호가 올바르지 않습니다.'),
    });
    renderApp('/login');

    await userEvent.type(screen.getByLabelText('아이디'), 'student01');
    await userEvent.type(screen.getByLabelText('비밀번호'), 'wrong');
    await userEvent.click(screen.getByRole('button', { name: '로그인' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('올바르지 않습니다');
  });

  it('학생은 관리자 화면을 볼 수 없습니다', () => {
    signIn(STUDENT);
    mockApi({});

    renderApp('/admin/users');

    expect(screen.getByRole('alert')).toHaveTextContent('권한이 없습니다');
  });

  it('API가 401을 돌려주면 로그아웃하고 로그인 화면으로 돌아갑니다', async () => {
    signIn(INSTRUCTOR);
    mockApi({
      'GET /api/courses': () => apiError(401, 'TOKEN_EXPIRED', '로그인이 만료되었습니다.'),
      'GET /api/assignments': () => apiError(401, 'TOKEN_EXPIRED', '로그인이 만료되었습니다.'),
    });

    renderApp('/assignments');

    expect(await screen.findByRole('heading', { name: '로그인' })).toBeInTheDocument();
    await waitFor(() => expect(sessionStorage.getItem(SESSION_KEY)).toBeNull());
  });

  it('로그아웃 버튼을 누르면 세션을 지웁니다', async () => {
    signIn(STUDENT);
    mockApi({ 'GET /api/courses': () => json([]), 'GET /api/assignments': () => json(EMPTY_PAGE) });
    renderApp('/assignments');

    await userEvent.click(await screen.findByRole('button', { name: '로그아웃' }));

    expect(screen.getByRole('heading', { name: '로그인' })).toBeInTheDocument();
    expect(sessionStorage.getItem(SESSION_KEY)).toBeNull();
  });
});
