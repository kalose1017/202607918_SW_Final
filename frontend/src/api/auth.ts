import type { CourseRead, LoginRequest, TokenRead, UserRead } from '../types/api';
import { apiFetch, jsonBody } from './client';

export function login(body: LoginRequest): Promise<TokenRead> {
  // 로그인 요청에는 이전 토큰을 붙이지 않습니다.
  return apiFetch<TokenRead>('/api/auth/login', jsonBody('POST', body), null);
}

export function getMe(): Promise<UserRead> {
  return apiFetch<UserRead>('/api/auth/me');
}

export function listCourses(): Promise<CourseRead[]> {
  return apiFetch<CourseRead[]>('/api/courses');
}
