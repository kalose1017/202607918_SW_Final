import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { getReviewDetail, submitReview } from '../api/reviews';
import { InstructorFeedback } from '../components/FeedbackPanel';
import { QueryStatus } from '../components/QueryStatus';
import type { FeedbackInstructorRead, ReviewCreate, ReviewDecision } from '../types/api';
import { errorMessage, formatDateTime, formatScore, VERDICT_LABELS } from '../utils/format';

const DECISION_LABELS: Record<ReviewDecision, string> = {
  APPROVE: '승인',
  EDIT_APPROVE: '수정 후 승인',
  REJECT: '반려',
};

function EditForm({
  feedback,
  isSubmitting,
  onSubmit,
  onCancel,
}: {
  feedback: FeedbackInstructorRead;
  isSubmitting: boolean;
  onSubmit: (body: ReviewCreate) => void;
  onCancel: () => void;
}) {
  const [rootCause, setRootCause] = useState(feedback.content.root_cause ?? '');
  const [hints, setHints] = useState<string[]>(() => {
    const original = feedback.content.hints ?? [];
    return [0, 1, 2].map((i) => original[i] ?? '');
  });
  const [comment, setComment] = useState('');

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    onSubmit({
      decision: 'EDIT_APPROVE',
      edited: { root_cause: rootCause, hints },
      comment: comment || undefined,
    });
  };

  return (
    <form className="form card" onSubmit={handleSubmit}>
      <h2>피드백 수정</h2>
      <label>
        원인
        <textarea
          rows={3}
          value={rootCause}
          onChange={(e) => setRootCause(e.target.value)}
          required
        />
      </label>
      {hints.map((hint, i) => (
        <label key={i}>
          힌트 {i + 1}단계
          <textarea
            rows={2}
            value={hint}
            onChange={(e) => setHints(hints.map((h, j) => (j === i ? e.target.value : h)))}
            required
          />
        </label>
      ))}
      <label>
        검토 의견 (선택)
        <input value={comment} onChange={(e) => setComment(e.target.value)} maxLength={1000} />
      </label>
      <p className="muted small">정답 코드를 그대로 적으면 정답 유출 검사에서 거부됩니다.</p>
      <div className="row">
        <button type="submit" className="button" disabled={isSubmitting}>
          수정 내용으로 승인
        </button>
        <button type="button" className="button secondary" onClick={onCancel}>
          취소
        </button>
      </div>
    </form>
  );
}

/** 검토 상세(S11): 코드·채점 결과·AI 피드백·검증 결과를 보고 승인·수정·반려 */
export function ReviewDetailPage() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [isEditing, setIsEditing] = useState(false);
  const [comment, setComment] = useState('');
  const [error, setError] = useState<string | null>(null);
  const query = useQuery({
    queryKey: ['review', id],
    queryFn: () => getReviewDetail(id),
    enabled: Number.isInteger(id) && id > 0,
  });
  const review = useMutation({
    mutationFn: (body: ReviewCreate) => submitReview(id, body),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['review-queue'] });
      await queryClient.invalidateQueries({ queryKey: ['review', id] });
      navigate('/reviews');
    },
    onError: (e) => {
      setError(errorMessage(e));
    },
  });
  const detail = query.data;
  const canReview = detail?.feedback.status === 'NEEDS_REVIEW';

  const decide = (decision: 'APPROVE' | 'REJECT') => {
    if (decision === 'REJECT' && !window.confirm('반려하면 학생에게 피드백이 공개되지 않습니다.')) {
      return;
    }
    setError(null);
    review.mutate({ decision, comment: comment || undefined });
  };

  return (
    <QueryStatus
      isLoading={query.isLoading}
      error={query.error}
      onRetry={() => void query.refetch()}
    >
      {detail && (
        <article>
          <p>
            <Link to="/reviews">← 검토 목록</Link>
          </p>
          <h1>
            {detail.submission.course_code} {detail.submission.assignment_title} ·{' '}
            {detail.submission.student_username} ({detail.submission.attempt_no}회차)
          </h1>
          <p className="muted">
            점수 {formatScore(detail.submission.score)} · 테스트 {detail.submission.passed_count}/
            {detail.submission.test_count} 통과 · {formatDateTime(detail.submission.submitted_at)}
          </p>

          <div className="grid2 top">
            <div>
              <section className="card">
                <h2>제출한 코드</h2>
                <pre aria-label="제출한 코드">{detail.submission.source_code}</pre>
              </section>
              {detail.submission.compile_output && (
                <section className="card">
                  <h2>컴파일 오류</h2>
                  <pre>{detail.submission.compile_output}</pre>
                </section>
              )}
              <section className="card">
                <h2>테스트별 결과</h2>
                <table className="table">
                  <thead>
                    <tr>
                      <th>테스트</th>
                      <th>판정</th>
                      <th>실제 출력 / 오류</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.submission.results.map((r) => (
                      <tr key={r.test_case_id}>
                        <td>
                          {r.name} {r.is_hidden && <span className="badge closed">히든</span>}
                        </td>
                        <td>{VERDICT_LABELS[r.verdict]}</td>
                        <td>
                          <pre>
                            {[r.actual_output, r.verdict === 'CE' ? null : r.stderr]
                              .filter(Boolean)
                              .join('\n') || '-'}
                          </pre>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            </div>
            <div>
              <InstructorFeedback feedback={detail.feedback} />
              {detail.reviews.length > 0 && (
                <section className="card">
                  <h2>검토 이력</h2>
                  <ul>
                    {detail.reviews.map((r) => (
                      <li key={r.id}>
                        {DECISION_LABELS[r.decision]} · {formatDateTime(r.reviewed_at)}
                        {r.comment && ` · ${r.comment}`}
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </div>
          </div>

          {error && (
            <p className="alert" role="alert">
              {error}
            </p>
          )}
          {!canReview && <p className="notice">이미 처리된 피드백입니다.</p>}
          {canReview && isEditing && (
            <EditForm
              feedback={detail.feedback}
              isSubmitting={review.isPending}
              onSubmit={(body) => {
                setError(null);
                review.mutate(body);
              }}
              onCancel={() => setIsEditing(false)}
            />
          )}
          {canReview && !isEditing && (
            <section className="card">
              <h2>검토 결정</h2>
              <label className="form">
                검토 의견 (선택)
                <input
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  maxLength={1000}
                />
              </label>
              <div className="row">
                <button
                  type="button"
                  className="button"
                  onClick={() => decide('APPROVE')}
                  disabled={review.isPending}
                >
                  승인
                </button>
                <button
                  type="button"
                  className="button secondary"
                  onClick={() => setIsEditing(true)}
                  disabled={review.isPending}
                >
                  수정 후 승인
                </button>
                <button
                  type="button"
                  className="button danger"
                  onClick={() => decide('REJECT')}
                  disabled={review.isPending}
                >
                  반려
                </button>
              </div>
            </section>
          )}
        </article>
      )}
    </QueryStatus>
  );
}
