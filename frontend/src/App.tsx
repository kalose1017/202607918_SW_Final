import { useEffect, useState } from 'react';
import { getHealth } from './api/health';
import type { HealthRead } from './types/api';

type HealthState =
  { kind: 'loading' } | { kind: 'ok'; data: HealthRead } | { kind: 'error'; message: string };

export default function App() {
  const [health, setHealth] = useState<HealthState>({ kind: 'loading' });

  useEffect(() => {
    let active = true;
    getHealth()
      .then((data) => {
        if (active) setHealth({ kind: 'ok', data });
      })
      .catch((error: unknown) => {
        const message = error instanceof Error ? error.message : '알 수 없는 오류입니다.';
        if (active) setHealth({ kind: 'error', message });
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="app">
      <h1>AI 자동 채점·피드백 시스템</h1>
      {health.kind === 'loading' && <p>서버 상태를 확인하는 중입니다…</p>}
      {health.kind === 'ok' && <p>서버 상태: 정상 ({health.data.environment})</p>}
      {health.kind === 'error' && <p role="alert">서버에 연결하지 못했습니다. {health.message}</p>}
    </main>
  );
}
