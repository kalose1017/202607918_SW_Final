/** 백엔드 공통 오류 응답 형식 (코딩 규칙 5.4) */
export interface ErrorResponse {
  error: {
    code: string;
    message: string;
    detail: unknown;
  };
}

/** GET /api/health 응답 */
export interface HealthRead {
  status: string;
  environment: string;
}

export type Role = 'STUDENT' | 'INSTRUCTOR' | 'ADMIN';
export type Language = 'JAVA' | 'C' | 'CPP';
export type ReviewMode = 'AUTO' | 'ALL';

/** 목록 응답 (코딩 규칙 5.6) */
export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

// ───────── 인증·사용자·과목

export interface UserRead {
  id: number;
  username: string;
  name: string;
  role: Role;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface TokenRead {
  access_token: string;
  token_type: 'bearer';
  expires_in: number;
  user: UserRead;
}

export interface AdminUserRead extends UserRead {
  created_at: string;
}

export interface UserCreate {
  username: string;
  name: string;
  role: Role;
  password: string;
}

export interface CourseRead {
  id: number;
  code: string;
  title: string;
  instructor_id: number;
}

export interface EnrollmentListRead {
  course_id: number;
  student_ids: number[];
}

// ───────── 과제·테스트케이스

export interface TestCaseCreate {
  name: string;
  input_data: string;
  expected_output: string;
  weight: number;
  is_hidden: boolean;
}

export type TestCaseUpdate = TestCaseCreate;

export interface TestCaseRead extends TestCaseCreate {
  id: number;
}

/** 학생에게 보이는 공개 테스트케이스. 히든 여부 필드가 없습니다. */
export interface PublicTestCaseRead {
  id: number;
  name: string;
  input_data: string;
  expected_output: string;
  weight: number;
}

export interface AssignmentFields {
  title: string;
  description: string;
  languages: Language[];
  time_limit_ms: number;
  memory_limit_mb: number;
  max_attempts: number;
  due_at: string | null;
  review_mode: ReviewMode;
  reference_solution: string | null;
}

export interface AssignmentCreate extends AssignmentFields {
  course_id: number;
  test_cases: TestCaseCreate[];
}

export type AssignmentUpdate = AssignmentFields;

export interface AssignmentSummaryRead {
  id: number;
  course_id: number;
  course_code: string;
  course_title: string;
  title: string;
  languages: Language[];
  due_at: string | null;
  max_attempts: number;
  is_open: boolean;
  attempts_used: number | null;
}

interface AssignmentDetailBase {
  id: number;
  course_id: number;
  course_code: string;
  course_title: string;
  title: string;
  description: string;
  languages: Language[];
  time_limit_ms: number;
  memory_limit_mb: number;
  max_attempts: number;
  due_at: string | null;
  is_open: boolean;
  total_weight: number;
}

export interface AssignmentStudentRead extends AssignmentDetailBase {
  view: 'student';
  attempts_used: number;
  public_test_cases: PublicTestCaseRead[];
  hidden_test_case_count: number;
}

export interface AssignmentInstructorRead extends AssignmentDetailBase {
  view: 'instructor';
  review_mode: ReviewMode;
  reference_solution: string | null;
  test_cases: TestCaseRead[];
}

export type AssignmentDetailRead = AssignmentStudentRead | AssignmentInstructorRead;

// ───────── 제출·채점 결과

export type SubmissionStatus = 'QUEUED' | 'RUNNING' | 'GRADED' | 'ERROR';
export type Verdict = 'AC' | 'WA' | 'CE' | 'RE' | 'TLE' | 'MLE' | 'OLE';

export interface SubmissionCreate {
  language: Language;
  source_code: string;
}

export interface SubmissionSummaryRead {
  id: number;
  assignment_id: number;
  assignment_title: string;
  course_code: string;
  student_id: number;
  student_username: string | null;
  language: Language;
  status: SubmissionStatus;
  score: number | null;
  attempt_no: number;
  max_attempts: number;
  submitted_at: string;
}

interface ResultBase {
  test_case_id: number;
  name: string;
  weight: number;
  verdict: Verdict;
  points: number;
}

/** 학생에게 보이는 공개 테스트 결과: 입력·출력까지 포함 */
export interface PublicResultRead extends ResultBase {
  is_hidden: false;
  time_ms: number | null;
  input_data: string;
  expected_output: string;
  actual_output: string | null;
  stderr: string | null;
}

/** 학생에게 보이는 히든 테스트 결과: 통과 여부와 점수만 */
export interface HiddenResultRead extends ResultBase {
  is_hidden: true;
}

export interface FullResultRead extends ResultBase {
  is_hidden: boolean;
  time_ms: number | null;
  input_data: string;
  expected_output: string;
  actual_output: string | null;
  stderr: string | null;
}

// ───────── AI 피드백

export type FeedbackStatus =
  'PENDING' | 'VERIFIED' | 'NEEDS_REVIEW' | 'APPROVED' | 'REJECTED' | 'FALLBACK' | 'UNAVAILABLE';
export type FeedbackSource = 'ai_verified' | 'ai_reviewed' | 'rule_based' | 'rule_reviewed';

export interface EvidenceRead {
  type: 'log' | 'code' | 'test';
  quote: string;
  ref: string;
}

export interface FeedbackContentRead {
  error_type: string;
  root_cause: string;
  evidence: EvidenceRead[];
  hints: string[];
  concepts: string[];
}

/** 학생용: 공개된 피드백 내용만 담깁니다(신뢰도·검증 내역 없음). */
export interface FeedbackStudentRead {
  state: 'published' | 'pending' | 'reviewing' | 'unavailable';
  source: FeedbackSource | null;
  content: FeedbackContentRead | null;
}

export interface VerificationCheck {
  name: string;
  passed: boolean;
  detail: string;
  metrics: Record<string, number>;
}

export interface FeedbackInstructorRead {
  id: number;
  version: number;
  status: FeedbackStatus;
  source: FeedbackSource | null;
  model: string | null;
  confidence: number | null;
  content: Partial<FeedbackContentRead> & { confidence?: number };
  verification: {
    passed?: boolean;
    checks?: VerificationCheck[];
    route?: string;
    attempts?: { model: string | null; failures: string[] }[];
  } | null;
  published_at: string | null;
}

interface SubmissionDetailBase extends SubmissionSummaryRead {
  source_code: string;
  compile_output: string | null;
  total_weight: number;
  passed_count: number;
  test_count: number;
}

export interface SubmissionStudentRead extends SubmissionDetailBase {
  view: 'student';
  results: (PublicResultRead | HiddenResultRead)[];
  feedback: FeedbackStudentRead | null;
}

export interface SubmissionInstructorRead extends SubmissionDetailBase {
  view: 'instructor';
  results: FullResultRead[];
  feedback: FeedbackInstructorRead | null;
}

export type SubmissionDetailRead = SubmissionStudentRead | SubmissionInstructorRead;

// ───────── 교수 검토·통계

export type ReviewDecision = 'APPROVE' | 'EDIT_APPROVE' | 'REJECT';

export interface ReviewQueueItemRead {
  feedback_id: number;
  submission_id: number;
  assignment_id: number;
  assignment_title: string;
  course_code: string;
  student_username: string | null;
  attempt_no: number;
  score: number | null;
  submitted_at: string;
  error_type: string | null;
  confidence: number | null;
  model: string | null;
  route: string | null;
}

export interface ReviewRead {
  id: number;
  reviewer_id: number;
  decision: ReviewDecision;
  comment: string | null;
  reviewed_at: string;
}

export interface ReviewDetailRead {
  feedback: FeedbackInstructorRead;
  submission: SubmissionInstructorRead;
  reviews: ReviewRead[];
}

export interface FeedbackEdit {
  root_cause?: string;
  hints?: string[];
  concepts?: string[];
}

export interface ReviewCreate {
  decision: ReviewDecision;
  edited?: FeedbackEdit;
  comment?: string;
}

export interface TestPassRateRead {
  test_case_id: number;
  name: string;
  is_hidden: boolean;
  passed: number;
  total: number;
}

export interface AssignmentStatsRead {
  assignment_id: number;
  assignment_title: string;
  course_code: string;
  enrolled_students: number;
  submitted_students: number;
  submission_count: number;
  graded_count: number;
  average_best_score: number | null;
  full_score_students: number;
  score_distribution: { label: string; count: number }[];
  error_types: Record<string, number>;
  test_pass_rates: TestPassRateRead[];
  feedback_status: Record<string, number>;
  review_pending: number;
  score_policy: 'best';
}

// ───────── 정확도 측정

export interface EvalRunRead {
  id: number;
  started_at: string;
  status: 'running' | 'finished';
  model: string | null;
  prompt_version: string | null;
  total_cases: number;
  done_cases: number;
  diagnosis_accuracy: number | null;
  citation_accuracy: number | null;
  leak_rate: number | null;
  meets_targets: boolean | null;
}

export interface EvalCaseResultRead {
  case_id: number;
  submission_id: number;
  expected_error_type: string;
  expected_root_cause: string;
  diagnosis_correct: boolean;
  citation_valid: boolean;
  leaked: boolean;
}

export interface EvalRunDetailRead extends EvalRunRead {
  by_error_type: Record<
    string,
    { cases: number; diagnosis_correct: number; citation_valid: number; leaked: number }
  >;
  results: EvalCaseResultRead[];
}

export interface EvalOverviewRead {
  targets: { diagnosis_accuracy: number; citation_accuracy: number; leak_rate: number };
  runs: EvalRunRead[];
  review: {
    reviewed: number;
    approved: number;
    edited: number;
    rejected: number;
    pending: number;
    approval_rate: number | null;
    edit_rate: number | null;
  };
}
