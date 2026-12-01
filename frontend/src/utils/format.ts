import { ApiError } from '../api/client';
import type { Language, Role, SubmissionStatus, Verdict } from '../types/api';

export const LANGUAGE_LABELS: Record<Language, string> = { JAVA: 'Java', C: 'C', CPP: 'C++' };
export const ROLE_LABELS: Record<Role, string> = {
  STUDENT: '학생',
  INSTRUCTOR: '교수',
  ADMIN: '관리자',
};

/** ISO 시각을 한국어 날짜·시간으로 보여 줍니다. 값이 없으면 '없음'. */
export function formatDateTime(iso: string | null): string {
  if (!iso) return '없음';
  return new Intl.DateTimeFormat('ko-KR', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Asia/Seoul',
  }).format(new Date(iso));
}

/** datetime-local 입력값(현지 시각)을 시간대가 붙은 ISO 문자열로 바꿉니다. */
export function localInputToIso(value: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

/** ISO 문자열을 datetime-local 입력값(현지 시각, 분 단위)으로 바꿉니다. */
export function isoToLocalInput(iso: string | null): string {
  if (!iso) return '';
  const date = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  );
}

/** 사용자에게 보여 줄 오류 문장. 서버 내부 정보는 노출하지 않습니다. (코딩 규칙 7.6) */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 422) return '입력값을 다시 확인해 주세요.';
    if (error.status >= 500) return '서버에 문제가 생겼습니다. 잠시 후 다시 시도해 주세요.';
    return error.message;
  }
  return '서버에 연결하지 못했습니다. 네트워크 상태를 확인해 주세요.';
}

export const STATUS_LABELS: Record<SubmissionStatus, string> = {
  QUEUED: '대기 중',
  RUNNING: '채점 중',
  GRADED: '채점 완료',
  ERROR: '시스템 오류',
};

export const VERDICT_LABELS: Record<Verdict, string> = {
  AC: '통과',
  WA: '오답',
  CE: '컴파일 오류',
  RE: '런타임 오류',
  TLE: '시간 초과',
  MLE: '메모리 초과',
  OLE: '출력 초과',
};

/** 점수를 "85.5점"처럼 보여 줍니다. 아직 없으면 '-'. */
export function formatScore(score: number | null): string {
  return score === null ? '-' : `${Number.isInteger(score) ? score : score.toFixed(1)}점`;
}
