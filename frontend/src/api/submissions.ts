import type {
  Page,
  SubmissionCreate,
  SubmissionDetailRead,
  SubmissionSummaryRead,
} from '../types/api';
import { apiFetch, jsonBody } from './client';

export function submitCode(
  assignmentId: number,
  body: SubmissionCreate,
): Promise<SubmissionSummaryRead> {
  return apiFetch<SubmissionSummaryRead>(
    `/api/assignments/${assignmentId}/submissions`,
    jsonBody('POST', body),
  );
}

export function listSubmissions(assignmentId?: number): Promise<Page<SubmissionSummaryRead>> {
  const params = new URLSearchParams({ limit: '100' });
  if (assignmentId) params.set('assignment_id', String(assignmentId));
  return apiFetch<Page<SubmissionSummaryRead>>(`/api/submissions?${params.toString()}`);
}

export function getSubmission(id: number): Promise<SubmissionDetailRead> {
  return apiFetch<SubmissionDetailRead>(`/api/submissions/${id}`);
}
