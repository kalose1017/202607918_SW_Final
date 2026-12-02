import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { listAssignments } from '../api/assignments';
import { downloadGradesCsv, getAssignmentStats } from '../api/reviews';
import { QueryStatus } from '../components/QueryStatus';
import type { AssignmentStatsRead } from '../types/api';
import { errorMessage, formatScore } from '../utils/format';

const ERROR_LABELS: Record<string, string> = {
  COMPILE_ERROR: '컴파일 오류',
  WRONG_ANSWER: '오답',
  RUNTIME_ERROR: '런타임 오류',
  TIME_LIMIT: '시간 초과',
  MEMORY_LIMIT: '메모리 초과',
  OUTPUT_LIMIT: '출력 초과',
};

/** 가로 막대 목록. 값은 텍스트로도 함께 보여 줍니다(색에만 의존하지 않음). */
function Bars({
  rows,
  unit,
}: {
  rows: { label: string; value: number; max: number }[];
  unit: string;
}) {
  if (rows.length === 0) return <p className="muted small">자료가 없습니다.</p>;
  return (
    <ul className="bars">
      {rows.map((row) => (
        <li key={row.label}>
          <span className="bar-label">{row.label}</span>
          <span className="bar-track" aria-hidden="true">
            <span
              className="bar-fill"
              style={{ width: `${row.max ? (row.value / row.max) * 100 : 0}%` }}
            />
          </span>
          <span className="bar-value">
            {row.value}
            {unit}
          </span>
        </li>
      ))}
    </ul>
  );
}

function StatsView({ stats }: { stats: AssignmentStatsRead }) {
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const maxBucket = Math.max(...stats.score_distribution.map((b) => b.count), 0);
  const maxError = Math.max(...Object.values(stats.error_types), 0);

  const handleDownload = async () => {
    setDownloadError(null);
    try {
      const blob = await downloadGradesCsv(stats.assignment_id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `assignment-${stats.assignment_id}-grades.csv`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setDownloadError(errorMessage(e));
    }
  };

  return (
    <>
      <div className="stat-cards">
        <div className="card">
          <span className="muted small">제출한 학생</span>
          <strong>
            {stats.submitted_students} / {stats.enrolled_students}명
          </strong>
        </div>
        <div className="card">
          <span className="muted small">평균 점수(학생별 최고점)</span>
          <strong>{formatScore(stats.average_best_score)}</strong>
        </div>
        <div className="card">
          <span className="muted small">만점 학생</span>
          <strong>{stats.full_score_students}명</strong>
        </div>
        <div className="card">
          <span className="muted small">검토 대기 피드백</span>
          <strong>
            <Link to="/reviews">{stats.review_pending}건</Link>
          </strong>
        </div>
      </div>
      <div className="grid2 top">
        <section className="card">
          <h2>점수 분포</h2>
          <Bars
            unit="명"
            rows={stats.score_distribution.map((b) => ({
              label: `${b.label}점`,
              value: b.count,
              max: maxBucket,
            }))}
          />
        </section>
        <section className="card">
          <h2>오류 유형 분포</h2>
          <Bars
            unit="건"
            rows={Object.entries(stats.error_types).map(([label, value]) => ({
              label: ERROR_LABELS[label] ?? label,
              value,
              max: maxError,
            }))}
          />
        </section>
      </div>
      <section className="card">
        <h2>테스트별 통과율</h2>
        <Bars
          unit="%"
          rows={stats.test_pass_rates.map((r) => ({
            label: `${r.name}${r.is_hidden ? ' (히든)' : ''}`,
            value: r.total ? Math.round((r.passed / r.total) * 100) : 0,
            max: 100,
          }))}
        />
      </section>
      <div className="row">
        <button type="button" className="button" onClick={() => void handleDownload()}>
          성적 CSV 내려받기
        </button>
        <span className="muted small">
          채점된 제출 {stats.graded_count}건 / 전체 {stats.submission_count}건 · 수강생 기준
        </span>
      </div>
      {downloadError && (
        <p className="alert" role="alert">
          {downloadError}
        </p>
      )}
    </>
  );
}

/** 교수 대시보드(S07): 과제별 제출 현황, 점수·오류 분포, 테스트별 통과율 */
export function DashboardPage() {
  const assignments = useQuery({
    queryKey: ['assignments', 'all'],
    queryFn: () => listAssignments(),
  });
  const items = assignments.data?.items ?? [];
  const [selected, setSelected] = useState<number | null>(null);
  const assignmentId = selected ?? items[0]?.id ?? null;
  const stats = useQuery({
    queryKey: ['stats', assignmentId],
    queryFn: () => getAssignmentStats(assignmentId ?? 0),
    enabled: assignmentId !== null,
  });

  return (
    <section>
      <h1>대시보드</h1>
      <QueryStatus
        isLoading={assignments.isLoading}
        error={assignments.error}
        isEmpty={items.length === 0}
        emptyText="담당 과제가 없습니다."
      >
        <label className="inline">
          과제
          <select value={assignmentId ?? ''} onChange={(e) => setSelected(Number(e.target.value))}>
            {items.map((a) => (
              <option key={a.id} value={a.id}>
                {a.course_code} {a.title}
              </option>
            ))}
          </select>
        </label>
        <QueryStatus
          isLoading={stats.isLoading}
          error={stats.error}
          onRetry={() => void stats.refetch()}
        >
          {stats.data && <StatsView stats={stats.data} />}
        </QueryStatus>
      </QueryStatus>
    </section>
  );
}
