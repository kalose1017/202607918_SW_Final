import { useState } from 'react';
import type {
  EvidenceRead,
  FeedbackContentRead,
  FeedbackInstructorRead,
  FeedbackSource,
  FeedbackStudentRead,
} from '../types/api';

const SOURCE_LABELS: Record<FeedbackSource, string> = {
  ai_verified: 'AI 작성 · 자동 검증 통과',
  ai_reviewed: 'AI 작성 · 교수 확인',
  rule_based: '자동 생성 기본 안내',
  rule_reviewed: '자동 생성 · 교수 확인',
};

const EVIDENCE_LABELS: Record<EvidenceRead['type'], string> = {
  log: '오류 메시지',
  code: '코드',
  test: '테스트',
};

const STATUS_LABELS: Record<FeedbackInstructorRead['status'], string> = {
  PENDING: '생성·검증 중',
  VERIFIED: '자동 검증 통과(공개)',
  NEEDS_REVIEW: '교수 검토 대기',
  APPROVED: '교수 승인(공개)',
  REJECTED: '반려',
  FALLBACK: '기본 안내로 대체(공개)',
  UNAVAILABLE: '피드백 없음',
};

/** 원인, 근거, 단계별 힌트(하나씩 펼침), 관련 개념 */
function FeedbackContent({ content }: { content: Partial<FeedbackContentRead> }) {
  const [shown, setShown] = useState(1);
  const hints = content.hints ?? [];
  return (
    <>
      <p>
        <strong>원인</strong> {content.root_cause}
      </p>
      {(content.evidence ?? []).length > 0 && (
        <>
          <h3 className="small">근거</h3>
          <ul className="evidence">
            {(content.evidence ?? []).map((e, i) => (
              <li key={i}>
                <span className="badge">{EVIDENCE_LABELS[e.type]}</span>{' '}
                <span className="muted small">{e.ref}</span>
                <pre>{e.quote}</pre>
              </li>
            ))}
          </ul>
        </>
      )}
      <h3 className="small">단계별 힌트</h3>
      <ol className="hints">
        {hints.slice(0, shown).map((hint, i) => (
          <li key={i}>{hint}</li>
        ))}
      </ol>
      {shown < hints.length && (
        <button type="button" className="button secondary" onClick={() => setShown(shown + 1)}>
          다음 힌트 보기 ({shown + 1}/{hints.length})
        </button>
      )}
      {(content.concepts ?? []).length > 0 && (
        <p className="muted small">관련 개념: {(content.concepts ?? []).join(', ')}</p>
      )}
    </>
  );
}

export function StudentFeedback({ feedback }: { feedback: FeedbackStudentRead }) {
  return (
    <section className="card" aria-labelledby="feedback-title">
      <div className="row between">
        <h2 id="feedback-title">피드백</h2>
        {feedback.source && <span className="badge ok">{SOURCE_LABELS[feedback.source]}</span>}
      </div>
      {feedback.state === 'pending' && (
        <p className="muted" role="status">
          피드백을 만들고 검증하는 중입니다…
        </p>
      )}
      {feedback.state === 'reviewing' && (
        <p className="muted">교수님이 확인한 뒤 피드백이 공개됩니다.</p>
      )}
      {feedback.state === 'unavailable' && (
        <p className="muted">
          이번 제출에는 피드백을 제공하지 못했습니다. 채점 결과를 참고해 주세요.
        </p>
      )}
      {feedback.state === 'published' && feedback.content && (
        <FeedbackContent content={feedback.content} />
      )}
      {feedback.state === 'published' && feedback.source?.startsWith('ai_') && (
        <p className="muted small">
          AI가 작성한 설명입니다. 점수는 테스트 결과로만 정해지며 이 설명과 관계없습니다.
        </p>
      )}
    </section>
  );
}

export function InstructorFeedback({ feedback }: { feedback: FeedbackInstructorRead }) {
  const checks = feedback.verification?.checks ?? [];
  return (
    <section className="card" aria-labelledby="feedback-title">
      <div className="row between">
        <h2 id="feedback-title">피드백 (교수용)</h2>
        <span className="badge">{STATUS_LABELS[feedback.status]}</span>
      </div>
      <dl className="facts">
        <dt>생성기</dt>
        <dd>{feedback.model ?? '-'}</dd>
        <dt>신뢰도</dt>
        <dd>{feedback.confidence === null ? '-' : feedback.confidence.toFixed(2)}</dd>
        <dt>공개 판단</dt>
        <dd>{feedback.verification?.route ?? '-'}</dd>
      </dl>
      {checks.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th>검증 항목</th>
              <th>결과</th>
              <th>내용</th>
            </tr>
          </thead>
          <tbody>
            {checks.map((c) => (
              <tr key={c.name}>
                <td>{c.name}</td>
                <td>{c.passed ? '통과' : '실패'}</td>
                <td className="small">{c.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {feedback.content.root_cause && <FeedbackContent content={feedback.content} />}
    </section>
  );
}
