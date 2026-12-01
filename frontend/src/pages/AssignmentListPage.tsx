import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { listAssignments } from '../api/assignments';
import { listCourses } from '../api/auth';
import { QueryStatus } from '../components/QueryStatus';
import { useAuth } from '../hooks/useAuth';
import type { AssignmentSummaryRead } from '../types/api';
import { formatDateTime, LANGUAGE_LABELS } from '../utils/format';

function AttemptsBadge({ item }: { item: AssignmentSummaryRead }) {
  if (item.attempts_used === null) return null;
  const left = Math.max(item.max_attempts - item.attempts_used, 0);
  return <span className="badge">남은 제출 {left}회</span>;
}

export function AssignmentListPage() {
  const { user } = useAuth();
  const [courseId, setCourseId] = useState<number | undefined>(undefined);
  const courses = useQuery({ queryKey: ['courses'], queryFn: listCourses });
  const assignments = useQuery({
    queryKey: ['assignments', courseId ?? 'all'],
    queryFn: () => listAssignments(courseId),
  });
  const canManage = user?.role === 'INSTRUCTOR' || user?.role === 'ADMIN';
  const items = assignments.data?.items ?? [];

  return (
    <section>
      <div className="row between">
        <h1>과제 목록</h1>
        {canManage && (
          <Link to="/assignments/new" className="button">
            새 과제
          </Link>
        )}
      </div>

      <label className="inline">
        과목
        <select
          value={courseId ?? ''}
          onChange={(e) => setCourseId(e.target.value ? Number(e.target.value) : undefined)}
        >
          <option value="">전체</option>
          {(courses.data ?? []).map((c) => (
            <option key={c.id} value={c.id}>
              {c.code} {c.title}
            </option>
          ))}
        </select>
      </label>

      <QueryStatus
        isLoading={assignments.isLoading}
        error={assignments.error}
        isEmpty={items.length === 0}
        emptyText="등록된 과제가 없습니다."
        onRetry={() => void assignments.refetch()}
      >
        <ul className="cards">
          {items.map((item) => (
            <li key={item.id} className="card">
              <div className="row between">
                <Link to={`/assignments/${item.id}`} className="title">
                  {item.title}
                </Link>
                <span className={item.is_open ? 'badge ok' : 'badge closed'}>
                  {item.is_open ? '제출 가능' : '마감'}
                </span>
              </div>
              <p className="muted small">
                {item.course_code} {item.course_title} · 마감 {formatDateTime(item.due_at)} ·{' '}
                {item.languages.map((l) => LANGUAGE_LABELS[l]).join(', ')}
              </p>
              <AttemptsBadge item={item} />
            </li>
          ))}
        </ul>
      </QueryStatus>
    </section>
  );
}
