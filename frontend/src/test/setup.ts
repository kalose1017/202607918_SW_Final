import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// vitest의 globals 옵션을 쓰지 않으므로, 테스트마다 렌더링한 화면을 직접 정리합니다.
afterEach(() => {
  cleanup();
});
