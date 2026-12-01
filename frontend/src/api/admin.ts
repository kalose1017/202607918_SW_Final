import type { AdminUserRead, EnrollmentListRead, Page, Role, UserCreate } from '../types/api';
import { apiFetch, jsonBody } from './client';

export function listUsers(role?: Role): Promise<Page<AdminUserRead>> {
  const params = new URLSearchParams({ limit: '100' });
  if (role) params.set('role', role);
  return apiFetch<Page<AdminUserRead>>(`/api/admin/users?${params.toString()}`);
}

export function createUser(body: UserCreate): Promise<AdminUserRead> {
  return apiFetch<AdminUserRead>('/api/admin/users', jsonBody('POST', body));
}

export function listEnrollments(courseId: number): Promise<EnrollmentListRead> {
  return apiFetch<EnrollmentListRead>(`/api/admin/courses/${courseId}/enrollments`);
}

export function enrollStudent(courseId: number, userId: number): Promise<void> {
  return apiFetch<void>(
    `/api/admin/courses/${courseId}/enrollments`,
    jsonBody('POST', { user_id: userId }),
  );
}
