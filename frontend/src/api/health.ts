import type { HealthRead } from '../types/api';
import { apiFetch } from './client';

export function getHealth(): Promise<HealthRead> {
  return apiFetch<HealthRead>('/api/health');
}
