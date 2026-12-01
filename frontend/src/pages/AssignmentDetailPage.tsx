import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { deleteAssignment, getAssignment } from '../api/assignments';
import { QueryStatus } from '../components/QueryStatus';
import { SubmitForm } from '../components/SubmitForm';
import { TestCaseManager } from '../components/TestCaseManager';
import type { AssignmentDetailRead, AssignmentStudentRead } from '../types/api';
import { errorMessage, formatDateTime, LANGUAGE_LABELS } from '../utils/format';

function Summary({ detail }: { detail: AssignmentDetailRead }) {
  return (
    <dl className="facts">
      <dt>과목</dt>
      <dd>
        {detail.course_code} {detail.course_title}
      </dd>
      <dt>언어</dt>
      <dd>{detail.languages.map((l) => LANGUAGE_LABELS[l]).join(', ')}</dd>
      <dt>마감</dt>
      <dd>
        {formatDateTime(detail.due_at)}{' '}
        {!detail.is_open && <span className="badge closed">마감</span>}
      </dd>
      <dt>제한</dt>
      <dd>
        시간 {detail.time_limit_ms}ms · 메모리 {detail.memory_limit_mb}MB · 최대 제출{' '}
        {detail.max_attempts}회
      </dd>
      <dt>총 배점</dt>
      <dd>{detail.total_weight}</dd>
    </dl>
  );
}

function StudentView({ detail }: { detail: AssignmentStudentRead }) {
  const left = Math.max(detail.max_attempts - detail.attempts_used, 0);
  return (
    <>
      <section className="card">
        <h2>공개 테스트케이스</h2>
        {detail.public_test_cases.length === 0 && (
          <p className="muted">공개된 테스트케이스가 없습니다.</p>
        )}
        <ul className="cases">
          {detail.public_test_cases.map((c) => (
            <li key={c.id} className="case">
              <strong>{c.name}</strong> <span className="muted small">배점 {c.weight}</span>
              <div className="grid2">
                <pre aria-label={`${c.name} 입력`}>{c.input_data || '(입력 없음)'}</pre>
                <pre aria-label={`${c.name} 기대 출력`}>{c.expected_output}</pre>
              </div>
            </li>
          ))}
        </ul>
        {detail.hidden_test_case_count > 0 && (
          <p className="muted small">
            이 밖에 히든 테스트케이스 {detail.hidden_test_case_count}개로도 채점합니다.
          </p>
        )}
      </section>
      <section className="card">
        <h2>코드 제출</h2>
        <p>
          지금까지 {detail.attempts_used}회 제출했고, 남은 제출은 {left}회입니다.{' '}
          <Link to={`/submissions?assignment=${detail.id}`}>내 제출 이력</Link>
        </p>
        {!detail.is_open && <p className="alert">마감된 과제라 제출할 수 없습니다.</p>}
        {detail.is_open && left === 0 && (
          <p className="alert">최대 제출 횟수를 모두 사용했습니다.</p>
        )}
        {detail.is_open && left > 0 && (
          <SubmitForm assignmentId={detail.id} languages={detail.languages} />
        )}
      </section>
    </>
  );
}

export function AssignmentDetailPage() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const query = useQuery({
    queryKey: ['assignment', id],
    queryFn: () => getAssignment(id),
    enabled: Number.isInteger(id) && id > 0,
  });
  const remove = useMutation({
    mutationFn: () => deleteAssignment(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['assignments'] });
      navigate('/assignments', { replace: true });
    },
    onError: (e) => setDeleteError(errorMessage(e)),
  });

  const detail = query.data;
  const handleDelete = () => {
    if (window.confirm('이 과제를 삭제할까요? 되돌릴 수 없습니다.')) remove.mutate();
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
            <Link to="/assignments">← 과제 목록</Link>
          </p>
          <div className="row between">
            <h1>{detail.title}</h1>
            {detail.view === 'instructor' && (
              <div className="row">
                <Link to={`/submissions?assignment=${detail.id}`} className="button secondary">
                  제출 현황
                </Link>
                <Link to={`/assignments/${detail.id}/edit`} className="button secondary">
                  과제 수정
                </Link>
                <button
                  type="button"
                  className="button danger"
                  onClick={handleDelete}
                  disabled={remove.isPending}
                >
                  과제 삭제
                </button>
              </div>
            )}
          </div>
          {deleteError && (
            <p className="alert" role="alert">
              {deleteError}
            </p>
          )}
          <Summary detail={detail} />
          <section className="card">
            <h2>설명</h2>
            <p className="pre-line">{detail.description || '설명이 없습니다.'}</p>
          </section>
          {detail.view === 'student' ? (
            <StudentView detail={detail} />
          ) : (
            <>
              <section className="card">
                <h2>검토 방식과 모범 답안</h2>
                <p>
                  AI 피드백 검토:{' '}
                  {detail.review_mode === 'ALL'
                    ? '모든 피드백을 교수가 검토'
                    : '검증 통과 시 자동 공개'}
                </p>
                <pre aria-label="모범 답안">{detail.reference_solution ?? '(등록하지 않음)'}</pre>
              </section>
              <TestCaseManager assignmentId={detail.id} cases={detail.test_cases} />
            </>
          )}
        </article>
      )}
    </QueryStatus>
  );
}
