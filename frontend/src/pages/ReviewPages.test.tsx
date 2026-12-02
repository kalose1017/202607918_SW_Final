import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiError, INSTRUCTOR, json, mockApi, renderApp, signIn, STUDENT } from '../test/render';
import type { AssignmentStatsRead, ReviewDetailRead, ReviewQueueItemRead } from '../types/api';

const QUEUE_ITEM: ReviewQueueItemRead = {
  feedback_id: 3,
  submission_id: 9,
  assignment_id: 1,
  assignment_title: '두 수의 합',
  course_code: 'CS101',
  student_username: 'student02',
  attempt_no: 1,
  score: 0,
  submitted_at: '2026-12-01T09:00:00Z',
  error_type: 'WRONG_ANSWER',
  confidence: 0.5,
  model: 'rule-based/v1',
  route: '신뢰도 0.50 < 기준 0.7',
};

const DETAIL: ReviewDetailRead = {
  feedback: {
    id: 3,
    version: 1,
    status: 'NEEDS_REVIEW',
    source: null,
    model: 'rule-based/v1',
    confidence: 0.5,
    content: {
      error_type: 'WRONG_ANSWER',
      root_cause: '출력이 다릅니다.',
      evidence: [{ type: 'test', quote: '공개 1', ref: '공개 1' }],
      hints: ['힌트1', '힌트2', '힌트3'],
      concepts: [],
    },
    verification: { passed: true, route: '신뢰도 0.50 < 기준 0.7', checks: [] },
    published_at: null,
  },
  submission: {
    view: 'instructor',
    id: 9,
    assignment_id: 1,
    assignment_title: '두 수의 합',
    course_code: 'CS101',
    student_id: 5,
    student_username: 'student02',
    language: 'JAVA',
    status: 'GRADED',
    score: 0,
    attempt_no: 1,
    max_attempts: 5,
    submitted_at: '2026-12-01T09:00:00Z',
    source_code: 'class Main {}',
    compile_output: null,
    total_weight: 100,
    passed_count: 0,
    test_count: 1,
    feedback: null,
    results: [
      {
        test_case_id: 1,
        name: '공개 1',
        is_hidden: false,
        weight: 100,
        verdict: 'WA',
        points: 0,
        time_ms: 3,
        input_data: '1 2\n',
        expected_output: '3\n',
        actual_output: '',
        stderr: null,
      },
    ],
  },
  reviews: [],
};

const STATS: AssignmentStatsRead = {
  assignment_id: 1,
  assignment_title: '두 수의 합',
  course_code: 'CS101',
  enrolled_students: 20,
  submitted_students: 18,
  submission_count: 25,
  graded_count: 25,
  average_best_score: 72.5,
  full_score_students: 6,
  score_distribution: [
    { label: '0~59', count: 5 },
    { label: '60~79', count: 4 },
    { label: '80~99', count: 3 },
    { label: '100', count: 6 },
  ],
  error_types: { WRONG_ANSWER: 9, COMPILE_ERROR: 4 },
  test_pass_rates: [{ test_case_id: 1, name: '공개 1', is_hidden: false, passed: 15, total: 25 }],
  feedback_status: { NEEDS_REVIEW: 2 },
  review_pending: 2,
  score_policy: 'best',
};

describe('피드백 검토 화면', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('검토 대기 목록을 보여 줍니다', async () => {
    signIn(INSTRUCTOR);
    mockApi({
      'GET /api/reviews/queue': () =>
        json({ items: [QUEUE_ITEM], total: 1, limit: 100, offset: 0 }),
    });
    renderApp('/reviews');

    expect(await screen.findByText('student02 (1회차)')).toBeInTheDocument();
    expect(screen.getByText('신뢰도 0.50 < 기준 0.7')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: '검토' })).toHaveAttribute('href', '/reviews/3');
  });

  it('검토할 것이 없으면 빈 목록 문구를 보여 줍니다', async () => {
    signIn(INSTRUCTOR);
    mockApi({
      'GET /api/reviews/queue': () => json({ items: [], total: 0, limit: 100, offset: 0 }),
    });
    renderApp('/reviews');

    expect(await screen.findByText('검토할 피드백이 없습니다.')).toBeInTheDocument();
  });

  it('승인하면 의견과 함께 보내고 목록으로 돌아갑니다', async () => {
    signIn(INSTRUCTOR);
    const fetchMock = mockApi({
      'GET /api/feedbacks/3': () => json(DETAIL),
      'POST /api/feedbacks/3/review': () => json(DETAIL),
      'GET /api/reviews/queue': () => json({ items: [], total: 0, limit: 100, offset: 0 }),
    });
    renderApp('/reviews/3');

    await userEvent.type(await screen.findByLabelText('검토 의견 (선택)'), '확인함');
    await userEvent.click(screen.getByRole('button', { name: '승인' }));

    expect(await screen.findByRole('heading', { name: 'AI 피드백 검토' })).toBeInTheDocument();
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ decision: 'APPROVE', comment: '확인함' });
  });

  it('수정 후 승인은 고친 원인과 힌트 3개를 보냅니다', async () => {
    signIn(INSTRUCTOR);
    const fetchMock = mockApi({
      'GET /api/feedbacks/3': () => json(DETAIL),
      'POST /api/feedbacks/3/review': () => json(DETAIL),
      'GET /api/reviews/queue': () => json({ items: [], total: 0, limit: 100, offset: 0 }),
    });
    renderApp('/reviews/3');

    await userEvent.click(await screen.findByRole('button', { name: '수정 후 승인' }));
    const hint2 = screen.getByLabelText('힌트 2단계');
    await userEvent.clear(hint2);
    await userEvent.type(hint2, '새 힌트');
    await userEvent.click(screen.getByRole('button', { name: '수정 내용으로 승인' }));

    await screen.findByRole('heading', { name: 'AI 피드백 검토' });
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      decision: 'EDIT_APPROVE',
      edited: { root_cause: '출력이 다릅니다.', hints: ['힌트1', '새 힌트', '힌트3'] },
    });
  });

  it('서버가 수정 내용을 거부하면 사유를 보여 줍니다', async () => {
    signIn(INSTRUCTOR);
    mockApi({
      'GET /api/feedbacks/3': () => json(DETAIL),
      'POST /api/feedbacks/3/review': () =>
        apiError(
          400,
          'EDIT_VERIFICATION_FAILED',
          '수정한 피드백이 정답 유출 검사를 통과하지 못했습니다.',
        ),
    });
    renderApp('/reviews/3');

    await userEvent.click(await screen.findByRole('button', { name: '수정 후 승인' }));
    await userEvent.click(screen.getByRole('button', { name: '수정 내용으로 승인' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('정답 유출');
  });

  it('이미 처리된 피드백에는 결정 버튼이 없습니다', async () => {
    signIn(INSTRUCTOR);
    mockApi({
      'GET /api/feedbacks/3': () =>
        json({ ...DETAIL, feedback: { ...DETAIL.feedback, status: 'APPROVED' } }),
    });
    renderApp('/reviews/3');

    expect(await screen.findByText('이미 처리된 피드백입니다.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '승인' })).not.toBeInTheDocument();
  });

  it('학생은 검토 화면에 들어갈 수 없습니다', () => {
    signIn(STUDENT);
    mockApi({});
    renderApp('/reviews');

    expect(screen.getByRole('alert')).toHaveTextContent('권한이 없습니다');
  });
});

describe('대시보드', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('첫 과제의 통계를 숫자와 막대로 보여 줍니다', async () => {
    signIn(INSTRUCTOR);
    mockApi({
      'GET /api/assignments': () =>
        json({
          items: [
            {
              id: 1,
              course_id: 1,
              course_code: 'CS101',
              course_title: '실습',
              title: '두 수의 합',
              languages: ['JAVA'],
              due_at: null,
              max_attempts: 5,
              is_open: true,
              attempts_used: null,
            },
          ],
          total: 1,
          limit: 100,
          offset: 0,
        }),
      'GET /api/stats/assignments/1': () => json(STATS),
    });
    renderApp('/dashboard');

    expect(await screen.findByText('18 / 20명')).toBeInTheDocument();
    expect(screen.getByText('72.5점')).toBeInTheDocument();
    expect(screen.getByText('오답')).toBeInTheDocument();
    expect(screen.getByText('60%')).toBeInTheDocument(); // 공개 1: 15/25
    expect(screen.getByRole('link', { name: '2건' })).toHaveAttribute('href', '/reviews');
  });
});
