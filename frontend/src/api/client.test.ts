import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, apiFetch, setUnauthorizedHandler } from './client';

describe('apiFetch', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('토큰이 있으면 Authorization 헤더를 붙입니다', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);

    await apiFetch('/api/x', {}, 'abc');

    const headers = fetchMock.mock.calls[0][1].headers as Headers;
    expect(headers.get('Authorization')).toBe('Bearer abc');
  });

  it('오류 응답을 ApiError로 바꿉니다', async () => {
    const body = { error: { code: 'NOT_FOUND', message: '없습니다', detail: null } };
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status: 404 })),
    );

    await expect(apiFetch('/api/x')).rejects.toMatchObject({
      name: 'ApiError',
      status: 404,
      code: 'NOT_FOUND',
      message: '없습니다',
    });
  });

  it('JSON이 아닌 오류 응답도 ApiError로 바꿉니다', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('Bad Gateway', { status: 502 })));

    const error = await apiFetch('/api/x').catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(502);
  });

  it('토큰을 보낸 요청이 401을 받으면 등록한 처리 함수를 부릅니다', async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    const body = { error: { code: 'TOKEN_EXPIRED', message: '만료', detail: null } };
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status: 401 })),
    );

    await expect(apiFetch('/api/x', {}, 'old-token')).rejects.toMatchObject({ status: 401 });
    await expect(apiFetch('/api/login', {}, null)).rejects.toMatchObject({ status: 401 });

    // 토큰 없이 보낸 로그인 실패는 로그아웃 처리 대상이 아닙니다.
    expect(handler).toHaveBeenCalledTimes(1);
    setUnauthorizedHandler(null);
  });

  it('204 응답은 undefined를 돌려줍니다', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })));

    await expect(apiFetch('/api/x')).resolves.toBeUndefined();
  });
});
