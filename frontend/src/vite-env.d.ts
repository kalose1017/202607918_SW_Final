/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 백엔드 API 주소. 비워 두면 같은 출처(개발 시 Vite 프록시)로 요청합니다. */
  readonly VITE_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
