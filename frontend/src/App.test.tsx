import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import App from './App';

function mockFetch(response: Response) {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response));
}

describe('App', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('요청 중에는 로딩 문구를 보여 줍니다', () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise<Response>(() => {})),
    );

    render(<App />);

    expect(screen.getByText(/확인하는 중/)).toBeInTheDocument();
  });

  it('서버가 정상이면 상태를 보여 줍니다', async () => {
    mockFetch(new Response(JSON.stringify({ status: 'ok', environment: 'test' }), { status: 200 }));

    render(<App />);

    expect(await screen.findByText(/서버 상태: 정상/)).toBeInTheDocument();
  });

  it('서버가 오류를 돌려주면 오류 문구를 보여 줍니다', async () => {
    mockFetch(
      new Response(
        JSON.stringify({
          error: { code: 'INTERNAL_ERROR', message: '서버 내부 오류', detail: null },
        }),
        { status: 500 },
      ),
    );

    render(<App />);

    expect(await screen.findByRole('alert')).toHaveTextContent('서버 내부 오류');
  });
});
