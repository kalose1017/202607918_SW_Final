import type { Role } from '../types/api';

/** 로그인 후 역할별 첫 화면 */
export function homePathFor(role: Role): string {
  return role === 'ADMIN' ? '/admin/users' : '/assignments';
}

/** React Router v7 동작을 미리 켭니다(업그레이드 대비, 경고 제거). */
export const ROUTER_FUTURE = { v7_startTransition: true, v7_relativeSplatPath: true } as const;
