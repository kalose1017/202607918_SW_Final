import { useQuery } from '@tanstack/react-query';
import { Link, useSearchParams } from 'react-router-dom';
import { listSubmissions } from '../api/submissions';
import { QueryStatus } from '../components/QueryStatus';
import { useAuth } from '../hooks/useAuth';
import { formatDateTime, formatScore, LANGUAGE_LABELS, STATUS_LABELS } from '../utils/format';

/** 제출 이력(S06). 학생은 본인 제출, 교수는 담당 과목 제출을 봅니다. */
export function SubmissionListPage() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const assignmentId = Number(params.get('assignment')) || undefined;
  const query = useQuery({
    queryKey: ['submissions', assignmentId ?? 'all'],
    queryFn: () => listSubmissions(assignmentId),
  });
  const items = query.data?.items ?? [];
  const isStudent = user?.role === 'STUDENT';

  return (
    <section>
      <h1>{isStudent ? '내 제출 이력' : '제출 현황'}</h1>
      {assignmentId && (
        <p>
          <Link to={`/assignments/${assignmentId}`}>← 과제로 돌아가기</Link>{' '}
          <Link to="/submissions">전체 보기</Link>
        </p>
      )}
      <QueryStatus
        isLoading={query.isLoading}
        error={query.error}
        isEmpty={items.length === 0}
        emptyText="아직 제출한 기록이 없습니다."
        onRetry={() => void query.refetch()}
      >
        <table className="table">
          <thead>
            <tr>
              <th>번호</th>
              <th>과제</th>
              {!isStudent && <th>학생</th>}
              <th>회차</th>
              <th>언어</th>
              <th>상태</th>
              <th>점수</th>
              <th>제출 시각</th>
            </tr>
          </thead>
          <tbody>
            {items.map((s) => (
              <tr key={s.id}>
                <td>
                  <Link to={`/submissions/${s.id}`}>#{s.id}</Link>
                </td>
                <td>
                  {s.course_code} {s.assignment_title}
                </td>
                {!isStudent && <td>{s.student_username}</td>}
                <td>
                  {s.attempt_no}/{s.max_attempts}
                </td>
                <td>{LANGUAGE_LABELS[s.language]}</td>
                <td>{STATUS_LABELS[s.status]}</td>
                <td>{formatScore(s.score)}</td>
                <td>{formatDateTime(s.submitted_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {query.data && query.data.total > items.length && (
          <p className="muted small">
            전체 {query.data.total}건 중 최근 {items.length}건을 표시합니다.
          </p>
        )}
      </QueryStatus>
    </section>
  );
}
