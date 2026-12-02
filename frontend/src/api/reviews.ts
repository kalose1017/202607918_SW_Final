import type {
  AssignmentStatsRead,
  Page,
  ReviewCreate,
  ReviewDetailRead,
  ReviewQueueItemRead,
} from '../types/api';
import { apiDownload, apiFetch, jsonBody } from './client';

export function listReviewQueue(assignmentId?: number): Promise<Page<ReviewQueueItemRead>> {
  const params = new URLSearchParams({ limit: '100' });
  if (assignmentId) params.set('assignment_id', String(assignmentId));
  return apiFetch<Page<ReviewQueueItemRead>>(`/api/reviews/queue?${params.toString()}`);
}

export function getReviewDetail(feedbackId: number): Promise<ReviewDetailRead> {
  return apiFetch<ReviewDetailRead>(`/api/feedbacks/${feedbackId}`);
}

export function submitReview(feedbackId: number, body: ReviewCreate): Promise<ReviewDetailRead> {
  return apiFetch<ReviewDetailRead>(`/api/feedbacks/${feedbackId}/review`, jsonBody('POST', body));
}

export function getAssignmentStats(assignmentId: number): Promise<AssignmentStatsRead> {
  return apiFetch<AssignmentStatsRead>(`/api/stats/assignments/${assignmentId}`);
}

export function downloadGradesCsv(assignmentId: number): Promise<Blob> {
  return apiDownload(`/api/stats/assignments/${assignmentId}/grades.csv`);
}
