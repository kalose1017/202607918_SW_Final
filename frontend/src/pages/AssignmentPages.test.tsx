import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiError, INSTRUCTOR, json, mockApi, renderApp, signIn, STUDENT } from '../test/render';
import type {
  AssignmentInstructorRead,
  AssignmentStudentRead,
  AssignmentSummaryRead,
} from '../types/api';

const SUMMARY: AssignmentSummaryRead = {
  id: 1,
  course_id: 1,
  course_code: 'CS101',
  course_title: '가상 프로그래밍 실습',
  title: '두 수의 합',
  languages: ['JAVA'],
  due_at: '2027-01-15T14:59:59Z',
  max_attempts: 10,
  is_open: true,
  attempts_used: 3,
};

const BASE = {
  id: 1,
  course_id: 1,
  course_code: 'CS101',
  course_title: '가상 프로그래밍 실습',
  title: '두 수의 합',
  description: '두 정수를 더하세요.',
  languages: ['JAVA' as const],
  time_limit_ms: 2000,
  memory_limit_mb: 256,
  max_attempts: 10,
  due_at: '2027-01-15T14:59:59Z',
  is_open: true,
  total_weight: 100,
};

const STUDENT_DETAIL: AssignmentStudentRead = {
  ...BASE,
  view: 'student',
  attempts_used: 3,
  public_test_cases: [
    { id: 11, name: '공개 1', input_data: '1 2\n', expected_output: '3\n', weight: 40 },
  ],
  hidden_test_case_count: 2,
};

const INSTRUCTOR_DETAIL: AssignmentInstructorRead = {
  ...BASE,
  view: 'instructor',
  review_mode: 'AUTO',
  reference_solution: 'class Main {}',
  test_cases: [
    {
      id: 11,
      name: '공개 1',
      input_data: '1 2\n',
      expected_output: '3\n',
      weight: 40,
      is_hidden: false,
    },
    {
      id: 12,
      name: '히든 1',
      input_data: '5 5\n',
      expected_output: '10\n',
      weight: 60,
      is_hidden: true,
    },
  ],
};

const page = (items: AssignmentSummaryRead[]) => ({
  items,
  total: items.length,
  limit: 100,
  offset: 0,
});

describe('과제 목록 화면', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('요청 중에는 로딩 문구를 보여 줍니다', () => {
    signIn(STUDENT);
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise<Response>(() => {})),
    );

    renderApp('/assignments');

    expect(screen.getByRole('status')).toHaveTextContent('불러오는 중');
  });

  it('학생에게 과제와 남은 제출 횟수를 보여 주고 새 과제 버튼은 숨깁니다', async () => {
    signIn(STUDENT);
    mockApi({
      'GET /api/courses': () => json([]),
      'GET /api/assignments': () => json(page([SUMMARY])),
    });

    renderApp('/assignments');

    expect(await screen.findByRole('link', { name: '두 수의 합' })).toBeInTheDocument();
    expect(screen.getByText('남은 제출 7회')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: '새 과제' })).not.toBeInTheDocument();
  });

  it('과제가 없으면 빈 목록 문구를 보여 줍니다', async () => {
    signIn(INSTRUCTOR);
    mockApi({ 'GET /api/courses': () => json([]), 'GET /api/assignments': () => json(page([])) });

    renderApp('/assignments');

    expect(await screen.findByText('등록된 과제가 없습니다.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: '새 과제' })).toBeInTheDocument();
  });

  it('서버 오류는 내부 정보 없이 안내 문구로 보여 줍니다', async () => {
    signIn(STUDENT);
    mockApi({
      'GET /api/courses': () => json([]),
      'GET /api/assignments': () => apiError(500, 'INTERNAL_ERROR', 'Traceback ...'),
    });

    renderApp('/assignments');

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('서버에 문제가 생겼습니다');
    expect(alert).not.toHaveTextContent('Traceback');
  });
});

describe('과제 상세 화면', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('학생에게는 공개 테스트케이스와 히든 개수만 보여 줍니다', async () => {
    signIn(STUDENT);
    mockApi({ 'GET /api/assignments/1': () => json(STUDENT_DETAIL) });

    renderApp('/assignments/1');

    expect(await screen.findByRole('heading', { name: '두 수의 합' })).toBeInTheDocument();
    expect(screen.getByText('공개 1')).toBeInTheDocument();
    expect(screen.getByText(/히든 테스트케이스 2개/)).toBeInTheDocument();
    expect(screen.getByText(/남은 제출은 7회/)).toBeInTheDocument();
    expect(screen.queryByText('과제 수정')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('모범 답안')).not.toBeInTheDocument();
  });

  it('교수에게는 모범 답안과 히든을 포함한 모든 테스트케이스를 보여 줍니다', async () => {
    signIn(INSTRUCTOR);
    mockApi({ 'GET /api/assignments/1': () => json(INSTRUCTOR_DETAIL) });

    renderApp('/assignments/1');

    expect(await screen.findByLabelText('모범 답안')).toHaveTextContent('class Main {}');
    expect(screen.getByText('히든 1')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: '과제 수정' })).toBeInTheDocument();
  });

  it('볼 수 없는 과제는 서버 문구를 보여 줍니다', async () => {
    signIn(STUDENT);
    mockApi({
      'GET /api/assignments/9': () =>
        apiError(404, 'ASSIGNMENT_NOT_FOUND', '과제를 찾을 수 없습니다.'),
    });

    renderApp('/assignments/9');

    expect(await screen.findByRole('alert')).toHaveTextContent('과제를 찾을 수 없습니다.');
  });

  it('교수가 테스트케이스를 추가하면 POST 요청을 보냅니다', async () => {
    signIn(INSTRUCTOR);
    const fetchMock = mockApi({
      'GET /api/assignments/1': () => json(INSTRUCTOR_DETAIL),
      'POST /api/assignments/1/testcases': (init) =>
        json({ id: 13, ...JSON.parse(String(init?.body)) }, 201),
    });
    renderApp('/assignments/1');

    await userEvent.click(await screen.findByRole('button', { name: '테스트케이스 추가' }));
    await userEvent.type(screen.getByLabelText('이름'), '공개 2');
    await userEvent.type(screen.getByLabelText('기대 출력'), '7');
    await userEvent.click(screen.getByRole('button', { name: '추가' }));

    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({
      name: '공개 2',
      expected_output: '7',
      is_hidden: false,
    });
  });
});

describe('과제 만들기 화면', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('입력값을 서버 형식으로 바꿔 보내고 상세 화면으로 이동합니다', async () => {
    signIn(INSTRUCTOR);
    const fetchMock = mockApi({
      'GET /api/courses': () => json([{ id: 1, code: 'CS101', title: '실습', instructor_id: 2 }]),
      'POST /api/assignments': () => json(INSTRUCTOR_DETAIL, 201),
      'GET /api/assignments/1': () => json(INSTRUCTOR_DETAIL),
    });
    renderApp('/assignments/new');

    await userEvent.type(await screen.findByLabelText('제목'), '두 수의 합');
    await userEvent.click(screen.getByLabelText('C++'));
    await userEvent.click(screen.getByRole('button', { name: '과제 만들기' }));

    expect(await screen.findByRole('heading', { name: '두 수의 합' })).toBeInTheDocument();
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({
      course_id: 1,
      title: '두 수의 합',
      languages: ['JAVA', 'CPP'],
      due_at: null,
      reference_solution: null,
      test_cases: [],
    });
  });
});
