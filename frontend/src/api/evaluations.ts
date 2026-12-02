import type { EvalOverviewRead, EvalRunDetailRead, EvalRunRead } from '../types/api';
import { apiFetch } from './client';

export function getEvalOverview(): Promise<EvalOverviewRead> {
  return apiFetch<EvalOverviewRead>('/api/eval/runs');
}

export function startEvalRun(): Promise<EvalRunRead> {
  return apiFetch<EvalRunRead>('/api/eval/runs', { method: 'POST' });
}

export function getEvalRun(id: number): Promise<EvalRunDetailRead> {
  return apiFetch<EvalRunDetailRead>(`/api/eval/runs/${id}`);
}
