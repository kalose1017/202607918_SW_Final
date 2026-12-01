import type {
  AssignmentCreate,
  AssignmentDetailRead,
  AssignmentInstructorRead,
  AssignmentSummaryRead,
  AssignmentUpdate,
  Page,
  TestCaseCreate,
  TestCaseRead,
  TestCaseUpdate,
} from '../types/api';
import { apiFetch, jsonBody } from './client';

export function listAssignments(courseId?: number): Promise<Page<AssignmentSummaryRead>> {
  const params = new URLSearchParams({ limit: '100' });
  if (courseId) params.set('course_id', String(courseId));
  return apiFetch<Page<AssignmentSummaryRead>>(`/api/assignments?${params.toString()}`);
}

export function getAssignment(id: number): Promise<AssignmentDetailRead> {
  return apiFetch<AssignmentDetailRead>(`/api/assignments/${id}`);
}

export function createAssignment(body: AssignmentCreate): Promise<AssignmentInstructorRead> {
  return apiFetch<AssignmentInstructorRead>('/api/assignments', jsonBody('POST', body));
}

export function updateAssignment(
  id: number,
  body: AssignmentUpdate,
): Promise<AssignmentInstructorRead> {
  return apiFetch<AssignmentInstructorRead>(`/api/assignments/${id}`, jsonBody('PUT', body));
}

export function deleteAssignment(id: number): Promise<void> {
  return apiFetch<void>(`/api/assignments/${id}`, { method: 'DELETE' });
}

export function addTestCase(assignmentId: number, body: TestCaseCreate): Promise<TestCaseRead> {
  return apiFetch<TestCaseRead>(
    `/api/assignments/${assignmentId}/testcases`,
    jsonBody('POST', body),
  );
}

export function updateTestCase(
  assignmentId: number,
  caseId: number,
  body: TestCaseUpdate,
): Promise<TestCaseRead> {
  return apiFetch<TestCaseRead>(
    `/api/assignments/${assignmentId}/testcases/${caseId}`,
    jsonBody('PUT', body),
  );
}

export function deleteTestCase(assignmentId: number, caseId: number): Promise<void> {
  return apiFetch<void>(`/api/assignments/${assignmentId}/testcases/${caseId}`, {
    method: 'DELETE',
  });
}
