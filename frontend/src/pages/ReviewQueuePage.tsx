import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { listReviewQueue } from '../api/reviews';
import { QueryStatus } from '../components/QueryStatus';
import { formatDateTime, formatScore } from '../utils/format';

/** AI 피드백 검토 큐(S10): 교수 확인이 필요한 피드백 목록 */
export function ReviewQueuePage() {
  const query = useQuery({ queryKey: ['review-queue'], queryFn: () => listReviewQueue() });
  const items = query.data?.items ?? [];

  return (
    <section>
      <h1>AI 피드백 검토</h1>
      <p className="muted small">
        신뢰도가 낮거나 전수 검토 과제의 피드백입니다. 승인한 피드백만 학생에게 공개됩니다.
      </p>
      <QueryStatus
        isLoading={query.isLoading}
        error={query.error}
        isEmpty={items.length === 0}
        emptyText="검토할 피드백이 없습니다."
        onRetry={() => void query.refetch()}
      >
        <table className="table">
          <thead>
            <tr>
              <th>과제</th>
              <th>학생</th>
              <th>점수</th>
              <th>진단</th>
              <th>신뢰도</th>
              <th>검토 사유</th>
              <th>제출 시각</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.feedback_id}>
                <td>
                  {item.course_code} {item.assignment_title}
                </td>
                <td>
                  {item.student_username} ({item.attempt_no}회차)
                </td>
                <td>{formatScore(item.score)}</td>
                <td>{item.error_type ?? '-'}</td>
                <td>{item.confidence === null ? '-' : item.confidence.toFixed(2)}</td>
                <td className="small">{item.route ?? '-'}</td>
                <td>{formatDateTime(item.submitted_at)}</td>
                <td>
                  <Link to={`/reviews/${item.feedback_id}`} className="button secondary">
                    검토
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </QueryStatus>
    </section>
  );
}
