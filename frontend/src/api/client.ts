import type { ErrorResponse } from '../types/api';

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '';

/** 서버가 오류 응답을 돌려줬을 때 던지는 오류. 화면은 message만 보여 줍니다. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail: unknown;

  constructor(status: number, code: string, message: string, detail?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

// 로그인한 사용자의 토큰. AuthProvider가 로그인·로그아웃 때 바꿉니다.
let authToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setAuthToken(token: string | null): void {
  authToken = token;
}

/** 토큰이 만료되는 등 401을 받으면 호출할 함수(보통 로그아웃)를 등록합니다. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

function isErrorResponse(value: unknown): value is ErrorResponse {
  return (
    typeof value === 'object' &&
    value !== null &&
    'error' in value &&
    typeof (value as ErrorResponse).error?.message === 'string'
  );
}

/**
 * 서버 호출 공통 함수. 토큰 첨부와 오류 변환을 한곳에서 처리합니다. (코딩 규칙 7.4)
 * 컴포넌트에서 fetch를 직접 호출하지 않고 api/ 모듈을 통해 사용합니다.
 */
export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
  token: string | null = authToken,
): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set('Accept', 'application/json');
  if (init.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  const response = await fetch(`${BASE_URL}${path}`, { ...init, headers });

  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      // 본문이 JSON이 아니면 상태 코드로만 오류를 만듭니다.
    }
    if (response.status === 401 && token && unauthorizedHandler) {
      unauthorizedHandler();
    }
    if (isErrorResponse(body)) {
      throw new ApiError(response.status, body.error.code, body.error.message, body.error.detail);
    }
    throw new ApiError(response.status, 'HTTP_ERROR', '요청을 처리하지 못했습니다.');
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

/** 파일 내려받기(CSV 등). 토큰 첨부와 오류 변환은 apiFetch와 같습니다. */
export async function apiDownload(path: string, token: string | null = authToken): Promise<Blob> {
  const headers = new Headers();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const response = await fetch(`${BASE_URL}${path}`, { headers });
  if (!response.ok) {
    if (response.status === 401 && token && unauthorizedHandler) unauthorizedHandler();
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      // JSON이 아닌 오류 응답
    }
    if (isErrorResponse(body)) {
      throw new ApiError(response.status, body.error.code, body.error.message, body.error.detail);
    }
    throw new ApiError(response.status, 'HTTP_ERROR', '파일을 내려받지 못했습니다.');
  }
  return response.blob();
}

/** JSON 본문을 보내는 요청 옵션을 만듭니다. */
export function jsonBody(method: string, body: unknown): RequestInit {
  return { method, body: JSON.stringify(body) };
}
