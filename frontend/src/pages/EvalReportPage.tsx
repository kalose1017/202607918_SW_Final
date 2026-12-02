import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { getEvalOverview, getEvalRun, startEvalRun } from '../api/evaluations';
import { QueryStatus } from '../components/QueryStatus';
import type { EvalOverviewRead, EvalRunRead } from '../types/api';
import { errorMessage, formatDateTime } from '../utils/format';

const POLL_MS = 3000;

const ERROR_LABELS: Record<string, string> = {
  COMPILE_ERROR: '컴파일 오류',
  WRONG_ANSWER: '오답',
  RUNTIME_ERROR: '런타임 오류',
  TIME_LIMIT: '시간 초과',
  MEMORY_LIMIT: '메모리 초과',
  OUTPUT_LIMIT: '출력 초과',
};

const percent = (value: number | null) => (value === null ? '-' : `${(value * 100).toFixed(1)}%`);

/** 목표 달성 여부를 글자와 색으로 함께 보여 줍니다. */
function Metric({
  label,
  value,
  target,
  higherIsBetter,
}: {
  label: string;
  value: number | null;
  target: number;
  higherIsBetter: boolean;
}) {
  const met = value === null ? null : higherIsBetter ? value >= target : value <= target;
  return (
    <div className="card">
      <span className="muted small">{label}</span>
      <strong>{percent(value)}</strong>
      <span className={met === null ? 'muted small' : met ? 'badge ok' : 'badge closed'}>
        목표 {higherIsBetter ? '≥' : '≤'} {percent(target)}
        {met !== null && (met ? ' · 달성' : ' · 미달')}
      </span>
    </div>
  );
}

function RunDetail({ runId }: { runId: number }) {
  const query = useQuery({ queryKey: ['eval-run', runId], queryFn: () => getEvalRun(runId) });
  const detail = query.data;
  return (
    <QueryStatus isLoading={query.isLoading} error={query.error}>
      {detail && (
        <section className="card">
          <h2>측정 #{detail.id} 오류 유형별 결과</h2>
          <table className="table">
            <thead>
              <tr>
                <th>오류 유형</th>
                <th>케이스</th>
                <th>진단 정답</th>
                <th>근거 정확</th>
                <th>정답 유출</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(detail.by_error_type).map(([type, row]) => (
                <tr key={type}>
                  <td>{ERROR_LABELS[type] ?? type}</td>
                  <td>{row.cases}</td>
                  <td>
                    {row.diagnosis_correct}/{row.cases}
                  </td>
                  <td>
                    {row.citation_valid}/{row.cases}
                  </td>
                  <td>{row.leaked}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {detail.results.some((r) => !r.diagnosis_correct || !r.citation_valid || r.leaked) && (
            <>
              <h3 className="small">틀린 케이스</h3>
              <ul className="small">
                {detail.results
                  .filter((r) => !r.diagnosis_correct || !r.citation_valid || r.leaked)
                  .map((r) => (
                    <li key={r.case_id}>
                      #{r.case_id} {ERROR_LABELS[r.expected_error_type] ?? r.expected_error_type}:{' '}
                      {r.expected_root_cause}
                      {!r.diagnosis_correct && ' · 진단 틀림'}
                      {!r.citation_valid && ' · 근거 불일치'}
                      {r.leaked && ' · 정답 유출'}
                    </li>
                  ))}
              </ul>
            </>
          )}
        </section>
      )}
    </QueryStatus>
  );
}

function Overview({ data }: { data: EvalOverviewRead }) {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const latest: EvalRunRead | undefined = data.runs.find((r) => r.status === 'finished');
  const running = data.runs.find((r) => r.status === 'running');
  const start = useMutation({
    mutationFn: startEvalRun,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['eval'] }),
    onError: (e) => setError(errorMessage(e)),
  });
  const shownRun = selected ?? latest?.id ?? null;
  const review = data.review;

  return (
    <>
      <div className="row between">
        <p className="muted small">
          {latest
            ? `최근 측정 #${latest.id} · ${latest.model ?? '-'} / ${latest.prompt_version ?? '-'} · ${latest.done_cases}건`
            : '아직 완료된 측정이 없습니다.'}
        </p>
        <button
          type="button"
          className="button"
          onClick={() => {
            setError(null);
            start.mutate();
          }}
          disabled={start.isPending || Boolean(running)}
        >
          {running ? `측정 중 (${running.done_cases}/${running.total_cases})` : '정확도 측정 실행'}
        </button>
      </div>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      <div className="stat-cards">
        <Metric
          label="원인 진단 정확도"
          value={latest?.diagnosis_accuracy ?? null}
          target={data.targets.diagnosis_accuracy}
          higherIsBetter
        />
        <Metric
          label="근거 인용 정확도"
          value={latest?.citation_accuracy ?? null}
          target={data.targets.citation_accuracy}
          higherIsBetter
        />
        <Metric
          label="정답 유출률"
          value={latest?.leak_rate ?? null}
          target={data.targets.leak_rate}
          higherIsBetter={false}
        />
        <div className="card">
          <span className="muted small">교수 승인률(평가 세트)</span>
          <strong>{percent(review.approval_rate)}</strong>
          <span className="muted small">
            검토 {review.reviewed}건 · 수정 {review.edited} · 반려 {review.rejected} · 대기{' '}
            {review.pending}
          </span>
        </div>
      </div>

      <section className="card">
        <h2>측정 이력</h2>
        {data.runs.length === 0 ? (
          <p className="muted">측정 이력이 없습니다.</p>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>번호</th>
                <th>시작</th>
                <th>모델 / 프롬프트</th>
                <th>진단</th>
                <th>근거</th>
                <th>유출</th>
                <th>목표</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {data.runs.map((run) => (
                <tr key={run.id}>
                  <td>#{run.id}</td>
                  <td>{formatDateTime(run.started_at)}</td>
                  <td>
                    {run.model ?? '-'} / {run.prompt_version ?? '-'}
                  </td>
                  {run.status === 'running' ? (
                    <td colSpan={4} className="muted">
                      진행 중 {run.done_cases}/{run.total_cases}
                    </td>
                  ) : (
                    <>
                      <td>{percent(run.diagnosis_accuracy)}</td>
                      <td>{percent(run.citation_accuracy)}</td>
                      <td>{percent(run.leak_rate)}</td>
                      <td>{run.meets_targets ? '달성' : '미달'}</td>
                    </>
                  )}
                  <td>
                    {run.status === 'finished' && (
                      <button
                        type="button"
                        className="button secondary"
                        onClick={() => setSelected(run.id)}
                        aria-pressed={shownRun === run.id}
                      >
                        상세
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      {shownRun !== null && <RunDetail runId={shownRun} />}
      <p className="muted small">
        진단 정답: 오류 유형이 레이블과 같고, 오답이 아니면 레이블의 근거 문구를 인용함. 근거 정확:
        인용한 근거가 모두 원본 로그·코드·테스트에 있음. 각 케이스는 재시도 없이 한 번 생성해
        잽니다.
      </p>
    </>
  );
}

/** AI 정확도 리포트(S12): 측정 실행·이력 비교·목표 달성 여부 */
export function EvalReportPage() {
  const query = useQuery({
    queryKey: ['eval'],
    queryFn: getEvalOverview,
    refetchInterval: (q) =>
      q.state.data?.runs.some((r) => r.status === 'running') ? POLL_MS : false,
  });
  return (
    <section>
      <h1>AI 정확도 리포트</h1>
      <QueryStatus
        isLoading={query.isLoading}
        error={query.error}
        onRetry={() => void query.refetch()}
      >
        {query.data && <Overview data={query.data} />}
      </QueryStatus>
    </section>
  );
}
