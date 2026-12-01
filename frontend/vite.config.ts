import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// 개발 서버(5173)에서 /api 요청을 백엔드(8000)로 전달합니다.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
});
