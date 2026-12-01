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
