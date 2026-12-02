import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { getSubmission } from '../api/submissions';
import { InstructorFeedback, StudentFeedback } from '../components/FeedbackPanel';
import { QueryStatus } from '../components/QueryStatus';
import type {
  FullResultRead,
  HiddenResultRead,
  PublicResultRead,
  SubmissionDetailRead,
} from '../types/api';
import {
  formatDateTime,
  formatScore,
  LANGUAGE_LABELS,
  STATUS_LABELS,
  VERDICT_LABELS,
} from '../utils/format';

export const POLL_INTERVAL_MS = 2000;

type AnyResult = PublicResultRead | HiddenResultRead | FullResultRead;

/** 피드백을 만드는 중이면 결과 화면을 계속 새로 고칩니다(교수 검토 대기는 제외). */
function isFeedbackPending(detail: SubmissionDetailRead | undefined): boolean {
  if (!detail?.feedback) return false;
  return detail.view === 'student'
    ? detail.feedback.state === 'pending'
    : detail.feedback.status === 'PENDING';
}

function isPending(detail: SubmissionDetailRead | undefined): boolean {
  return detail?.status === 'QUEUED' || detail?.status === 'RUNNING';
}

function ResultRow({ result, showHiddenDetail }: { result: AnyResult; showHiddenDetail: boolean }) {
  const hasDetail = 'input_data' in result && (!result.is_hidden || showHiddenDetail);
  return (
    <li className="case">
      <div className="row between">
        <strong>
          {result.name} {result.is_hidden && <span className="badge closed">히든</span>}
        </strong>
        <span>
          <span className={result.verdict === 'AC' ? 'badge ok' : 'badge closed'}>
            {VERDICT_LABELS[result.verdict]}
          </span>{' '}
          <span className="muted small">
            {result.points} / {result.weight}점
            {'time_ms' in result && result.time_ms !== null && ` · ${result.time_ms}ms`}
          </span>
        </span>
      </div>
      {hasDetail && (
        <div className="grid3">
          <pre aria-label={`${result.name} 입력`}>{result.input_data || '(입력 없음)'}</pre>
          <pre aria-label={`${result.name} 기대 출력`}>{result.expected_output}</pre>
          <pre aria-label={`${result.name} 실제 출력`}>{result.actual_output ?? '(출력 없음)'}</pre>
        </div>
      )}
      {hasDetail && result.verdict !== 'CE' && result.stderr && (
        <pre aria-label={`${result.name} 오류 메시지`}>{result.stderr}</pre>
      )}
      {result.is_hidden && !hasDetail && (
        <p className="muted small">히든 테스트는 통과 여부만 공개합니다.</p>
      )}
    </li>
  );
}

export function SubmissionDetailPage() {
  const id = Number(useParams().id);
  const query = useQuery({
    queryKey: ['submission', id],
    queryFn: () => getSubmission(id),
    enabled: Number.isInteger(id) && id > 0,
    // 채점이 끝날 때까지만 주기적으로 다시 불러옵니다. 화면을 벗어나면 자동으로 멈춥니다.
    refetchInterval: (q) =>
      isPending(q.state.data) || isFeedbackPending(q.state.data) ? POLL_INTERVAL_MS : false,
  });
  const detail = query.data;

  return (
    <QueryStatus
      isLoading={query.isLoading}
      error={query.error}
      onRetry={() => void query.refetch()}
    >
      {detail && (
        <article>
          <p>
            <Link to={`/assignments/${detail.assignment_id}`}>← {detail.assignment_title}</Link>
          </p>
          <h1>
            제출 #{detail.id} ({detail.attempt_no}/{detail.max_attempts}회차)
          </h1>
          <dl className="facts">
            {detail.student_username && (
              <>
                <dt>학생</dt>
                <dd>{detail.student_username}</dd>
              </>
            )}
            <dt>상태</dt>
            <dd>
              <span role="status" className={detail.status === 'GRADED' ? 'badge ok' : 'badge'}>
                {STATUS_LABELS[detail.status]}
              </span>
              {isPending(detail) && <span className="muted small"> 자동으로 새로 고칩니다…</span>}
            </dd>
            <dt>점수</dt>
            <dd>
              <strong>{formatScore(detail.score)}</strong>
              {detail.status === 'GRADED' && (
                <span className="muted small">
                  {' '}
                  (테스트 {detail.passed_count}/{detail.test_count} 통과)
                </span>
              )}
            </dd>
            <dt>언어</dt>
            <dd>{LANGUAGE_LABELS[detail.language]}</dd>
            <dt>제출 시각</dt>
            <dd>{formatDateTime(detail.submitted_at)}</dd>
          </dl>

          {detail.status === 'ERROR' && (
            <p className="alert" role="alert">
              채점 환경에 문제가 생겨 채점하지 못했습니다. 코드의 문제가 아니며, 교수에게 재채점을
              요청해 주세요.
            </p>
          )}
          {detail.compile_output && (
            <section className="card">
              <h2>컴파일 오류</h2>
              <pre aria-label="컴파일 오류 메시지">{detail.compile_output}</pre>
            </section>
          )}
          {detail.results.length > 0 && (
            <section className="card">
              <h2>테스트별 결과</h2>
              <ul className="cases">
                {detail.results.map((r) => (
                  <ResultRow
                    key={r.test_case_id}
                    result={r}
                    showHiddenDetail={detail.view === 'instructor'}
                  />
                ))}
              </ul>
            </section>
          )}
          {detail.view === 'student' && detail.feedback && (
            <StudentFeedback feedback={detail.feedback} />
          )}
          {detail.view === 'instructor' && detail.feedback && (
            <InstructorFeedback feedback={detail.feedback} />
          )}
          <section className="card">
            <h2>제출한 코드</h2>
            <pre aria-label="제출한 코드">{detail.source_code}</pre>
          </section>
        </article>
      )}
    </QueryStatus>
  );
}
