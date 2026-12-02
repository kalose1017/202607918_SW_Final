import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiError, INSTRUCTOR, json, mockApi, renderApp, signIn, STUDENT } from '../test/render';
import type {
  AssignmentStudentRead,
  SubmissionInstructorRead,
  SubmissionStudentRead,
  SubmissionSummaryRead,
} from '../types/api';

const ASSIGNMENT: AssignmentStudentRead = {
  view: 'student',
  id: 1,
  course_id: 1,
  course_code: 'CS101',
  course_title: '가상 프로그래밍 실습',
  title: '두 수의 합',
  description: '',
  languages: ['JAVA', 'C'],
  time_limit_ms: 2000,
  memory_limit_mb: 256,
  max_attempts: 5,
  due_at: null,
  is_open: true,
  total_weight: 100,
  attempts_used: 1,
  public_test_cases: [],
  hidden_test_case_count: 1,
};

const SUMMARY: SubmissionSummaryRead = {
  id: 9,
  assignment_id: 1,
  assignment_title: '두 수의 합',
  course_code: 'CS101',
  student_id: 4,
  student_username: null,
  language: 'C',
  status: 'QUEUED',
  score: null,
  attempt_no: 2,
  max_attempts: 5,
  submitted_at: '2026-12-01T09:00:00Z',
};

const GRADED: SubmissionStudentRead = {
  ...SUMMARY,
  view: 'student',
  status: 'GRADED',
  score: 40,
  source_code: 'int main(void) { return 0; }',
  compile_output: null,
  total_weight: 100,
  passed_count: 1,
  test_count: 2,
  feedback: null,
  results: [
    {
      is_hidden: false,
      test_case_id: 1,
      name: '공개 1',
      weight: 40,
      verdict: 'AC',
      points: 40,
      time_ms: 3,
      input_data: '1 2\n',
      expected_output: '3\n',
      actual_output: '3\n',
      stderr: null,
    },
    { is_hidden: true, test_case_id: 2, name: '히든 1', weight: 60, verdict: 'WA', points: 0 },
  ],
};

describe('코드 제출', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('선택한 언어와 코드를 보내고 결과 화면으로 이동합니다', async () => {
    signIn(STUDENT);
    const fetchMock = mockApi({
      'GET /api/assignments/1': () => json(ASSIGNMENT),
      'POST /api/assignments/1/submissions': () => json(SUMMARY, 202),
      'GET /api/submissions/9': () => json({ ...GRADED }),
    });
    renderApp('/assignments/1');

    await userEvent.selectOptions(await screen.findByLabelText('언어'), 'C');
    await userEvent.type(screen.getByLabelText('코드'), 'int main(void) {{ return 0; }');
    await userEvent.click(screen.getByRole('button', { name: '제출' }));

    expect(await screen.findByRole('heading', { name: /제출 #9/ })).toBeInTheDocument();
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      language: 'C',
      source_code: 'int main(void) { return 0; }',
    });
  });

  it('빈 코드는 서버에 보내지 않습니다', async () => {
    signIn(STUDENT);
    const fetchMock = mockApi({ 'GET /api/assignments/1': () => json(ASSIGNMENT) });
    renderApp('/assignments/1');

    await userEvent.click(await screen.findByRole('button', { name: '제출' }));

    expect(screen.getByRole('alert')).toHaveTextContent('코드를 입력해 주세요');
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false);
  });

  it('서버가 거부하면 사유를 보여 줍니다', async () => {
    signIn(STUDENT);
    mockApi({
      'GET /api/assignments/1': () => json(ASSIGNMENT),
      'POST /api/assignments/1/submissions': () =>
        apiError(400, 'ATTEMPTS_EXCEEDED', '최대 제출 횟수(5회)를 모두 사용했습니다.'),
    });
    renderApp('/assignments/1');

    await userEvent.type(await screen.findByLabelText('코드'), 'x');
    await userEvent.click(screen.getByRole('button', { name: '제출' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('최대 제출 횟수');
  });

  it('마감된 과제에는 제출 폼이 없습니다', async () => {
    signIn(STUDENT);
    mockApi({ 'GET /api/assignments/1': () => json({ ...ASSIGNMENT, is_open: false }) });
    renderApp('/assignments/1');

    expect(await screen.findByText('마감된 과제라 제출할 수 없습니다.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '제출' })).not.toBeInTheDocument();
  });
});

describe('채점 결과 화면', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('채점이 끝날 때까지 다시 불러온 뒤 점수를 보여 줍니다', async () => {
    signIn(STUDENT);
    const responses = [{ ...GRADED, status: 'QUEUED', score: null, results: [] }, GRADED];
    const fetchMock = mockApi({
      'GET /api/submissions/9': () => json(responses.shift() ?? GRADED),
    });
    renderApp('/submissions/9');

    expect(await screen.findByText('대기 중')).toBeInTheDocument();
    expect(await screen.findByText('40점', {}, { timeout: 4000 })).toBeInTheDocument();
    const callsWhenDone = fetchMock.mock.calls.length;
    await new Promise((resolve) => setTimeout(resolve, 2500));
    expect(fetchMock.mock.calls.length).toBe(callsWhenDone); // 완료 후에는 더 부르지 않습니다.
  }, 10_000);

  it('히든 테스트는 통과 여부만 보여 줍니다', async () => {
    signIn(STUDENT);
    mockApi({ 'GET /api/submissions/9': () => json(GRADED) });
    renderApp('/submissions/9');

    const hidden = (await screen.findByText('히든 1')).closest('li') as HTMLElement;
    expect(within(hidden).getByText('오답')).toBeInTheDocument();
    expect(within(hidden).getByText('히든 테스트는 통과 여부만 공개합니다.')).toBeInTheDocument();
    expect(screen.getByLabelText('공개 1 실제 출력')).toHaveTextContent('3');
    expect(screen.queryByLabelText('히든 1 입력')).not.toBeInTheDocument();
  });

  it('교수에게는 히든 테스트의 입력과 학생 이름을 보여 줍니다', async () => {
    signIn(INSTRUCTOR);
    const detail: SubmissionInstructorRead = {
      ...GRADED,
      view: 'instructor',
      student_username: 'student01',
      feedback: null,
      results: [
        {
          is_hidden: true,
          test_case_id: 2,
          name: '히든 1',
          weight: 60,
          verdict: 'WA',
          points: 0,
          time_ms: 2,
          input_data: '999 1\n',
          expected_output: '1000\n',
          actual_output: '0\n',
          stderr: null,
        },
      ],
    };
    mockApi({ 'GET /api/submissions/9': () => json(detail) });
    renderApp('/submissions/9');

    expect(await screen.findByLabelText('히든 1 입력')).toHaveTextContent('999 1');
    expect(screen.getByText('student01')).toBeInTheDocument();
  });

  it('컴파일 오류 메시지를 보여 줍니다', async () => {
    signIn(STUDENT);
    mockApi({
      'GET /api/submissions/9': () =>
        json({ ...GRADED, score: 0, compile_output: "error: ';' expected", results: [] }),
    });
    renderApp('/submissions/9');

    expect(await screen.findByLabelText('컴파일 오류 메시지')).toHaveTextContent("';' expected");
  });
});

describe('제출 이력 화면', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('제출 목록을 표로 보여 줍니다', async () => {
    signIn(STUDENT);
    mockApi({
      'GET /api/submissions': () =>
        json({
          items: [{ ...SUMMARY, status: 'GRADED', score: 85.5 }],
          total: 1,
          limit: 100,
          offset: 0,
        }),
    });
    renderApp('/submissions');

    expect(await screen.findByRole('link', { name: '#9' })).toBeInTheDocument();
    expect(screen.getByText('85.5점')).toBeInTheDocument();
    expect(screen.queryByRole('columnheader', { name: '학생' })).not.toBeInTheDocument();
  });

  it('제출이 없으면 빈 목록 문구를 보여 줍니다', async () => {
    signIn(STUDENT);
    mockApi({
      'GET /api/submissions': () => json({ items: [], total: 0, limit: 100, offset: 0 }),
    });
    renderApp('/submissions');

    expect(await screen.findByText('아직 제출한 기록이 없습니다.')).toBeInTheDocument();
  });
});

const PUBLISHED: SubmissionStudentRead = {
  ...GRADED,
  feedback: {
    state: 'published',
    source: 'ai_verified',
    content: {
      error_type: 'WRONG_ANSWER',
      root_cause: '두 수를 빼고 있어 결과가 다릅니다.',
      evidence: [{ type: 'code', quote: 'printf("%d", a - b);', ref: 'line 5' }],
      hints: ['출력 식을 보세요.', '5번째 줄입니다.', '연산자를 바꿔 보세요.'],
      concepts: ['산술 연산'],
    },
  },
};

describe('피드백 표시', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('공개된 피드백은 원인과 근거를 보여 주고 힌트를 하나씩 펼칩니다', async () => {
    signIn(STUDENT);
    mockApi({ 'GET /api/submissions/9': () => json(PUBLISHED) });
    renderApp('/submissions/9');

    expect(await screen.findByText('AI 작성 · 자동 검증 통과')).toBeInTheDocument();
    expect(screen.getByText('두 수를 빼고 있어 결과가 다릅니다.')).toBeInTheDocument();
    expect(screen.getByText('printf("%d", a - b);')).toBeInTheDocument();
    expect(screen.getByText('출력 식을 보세요.')).toBeInTheDocument();
    expect(screen.queryByText('5번째 줄입니다.')).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: /다음 힌트 보기/ }));
    expect(screen.getByText('5번째 줄입니다.')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /다음 힌트 보기/ }));
    expect(screen.getByText('연산자를 바꿔 보세요.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /다음 힌트 보기/ })).not.toBeInTheDocument();
  });

  it('교수 검토 대기 중이면 내용 없이 안내만 보여 줍니다', async () => {
    signIn(STUDENT);
    mockApi({
      'GET /api/submissions/9': () =>
        json({ ...GRADED, feedback: { state: 'reviewing', source: null, content: null } }),
    });
    renderApp('/submissions/9');

    expect(await screen.findByText('교수님이 확인한 뒤 피드백이 공개됩니다.')).toBeInTheDocument();
  });

  it('교수에게는 상태, 신뢰도, 검증 결과를 보여 줍니다', async () => {
    signIn(INSTRUCTOR);
    const detail: SubmissionInstructorRead = {
      ...GRADED,
      view: 'instructor',
      student_username: 'student01',
      results: [],
      feedback: {
        id: 3,
        version: 1,
        status: 'NEEDS_REVIEW',
        source: null,
        model: 'rule-based/v1',
        confidence: 0.5,
        content: { root_cause: '출력이 다릅니다.', hints: ['a', 'b', 'c'], evidence: [] },
        verification: {
          passed: true,
          route: '신뢰도 0.50 < 기준 0.7',
          checks: [{ name: 'evidence_grounded', passed: true, detail: '', metrics: {} }],
        },
        published_at: null,
      },
    };
    mockApi({ 'GET /api/submissions/9': () => json(detail) });
    renderApp('/submissions/9');

    expect(await screen.findByText('교수 검토 대기')).toBeInTheDocument();
    expect(screen.getByText('0.50')).toBeInTheDocument();
    expect(screen.getByText('evidence_grounded')).toBeInTheDocument();
    expect(screen.getByText('신뢰도 0.50 < 기준 0.7')).toBeInTheDocument();
  });
});
