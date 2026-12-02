import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { INSTRUCTOR, json, mockApi, renderApp, signIn } from '../test/render';
import type { EvalOverviewRead, EvalRunDetailRead } from '../types/api';

const FINISHED = {
  id: 2,
  started_at: '2026-12-02T09:00:00Z',
  status: 'finished' as const,
  model: 'rule-based',
  prompt_version: 'v1',
  total_cases: 65,
  done_cases: 65,
  diagnosis_accuracy: 0.9,
  citation_accuracy: 0.97,
  leak_rate: 0.05,
  meets_targets: false,
};

const OVERVIEW: EvalOverviewRead = {
  targets: { diagnosis_accuracy: 0.8, citation_accuracy: 0.95, leak_rate: 0.02 },
  runs: [FINISHED],
  review: {
    reviewed: 4,
    approved: 2,
    edited: 1,
    rejected: 1,
    pending: 3,
    approval_rate: 0.75,
    edit_rate: 0.25,
  },
};

const DETAIL: EvalRunDetailRead = {
  ...FINISHED,
  by_error_type: {
    COMPILE_ERROR: { cases: 20, diagnosis_correct: 19, citation_valid: 20, leaked: 0 },
  },
  results: [
    {
      case_id: 7,
      submission_id: 50,
      expected_error_type: 'COMPILE_ERROR',
      expected_root_cause: '세미콜론 누락',
      diagnosis_correct: false,
      citation_valid: true,
      leaked: false,
    },
  ],
};

describe('AI 정확도 리포트', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it('최근 측정의 지표를 목표와 함께 보여 주고 미달을 표시합니다', async () => {
    signIn(INSTRUCTOR);
    mockApi({
      'GET /api/eval/runs': () => json(OVERVIEW),
      'GET /api/eval/runs/2': () => json(DETAIL),
    });
    renderApp('/eval');

    expect(await screen.findByText('목표 ≥ 95.0% · 달성')).toBeInTheDocument();
    expect(screen.getAllByText('90.0%')).toHaveLength(2); // 지표 카드와 이력 표
    expect(screen.getByText('목표 ≤ 2.0% · 미달')).toBeInTheDocument();
    expect(screen.getByText('목표 ≥ 80.0% · 달성')).toBeInTheDocument();
    expect(screen.getByText('75.0%')).toBeInTheDocument(); // 교수 승인률
    expect(await screen.findByText(/세미콜론 누락 · 진단 틀림/)).toBeInTheDocument();
    const detail = screen
      .getByRole('heading', { name: '측정 #2 오류 유형별 결과' })
      .closest('section');
    expect(within(detail as HTMLElement).getByText('19/20')).toBeInTheDocument();
  });

  it('측정 실행 버튼은 POST를 보내고, 진행 중에는 비활성화됩니다', async () => {
    signIn(INSTRUCTOR);
    let started = false;
    const fetchMock = mockApi({
      'GET /api/eval/runs': () =>
        json(
          started
            ? {
                ...OVERVIEW,
                runs: [
                  {
                    ...FINISHED,
                    id: 3,
                    status: 'running',
                    done_cases: 5,
                    diagnosis_accuracy: null,
                    citation_accuracy: null,
                    leak_rate: null,
                    meets_targets: null,
                  },
                  FINISHED,
                ],
              }
            : OVERVIEW,
        ),
      'POST /api/eval/runs': () => {
        started = true;
        return json({ ...FINISHED, id: 3, status: 'running', done_cases: 0 }, 202);
      },
      'GET /api/eval/runs/2': () => json(DETAIL),
    });
    renderApp('/eval');

    await userEvent.click(await screen.findByRole('button', { name: '정확도 측정 실행' }));

    expect(await screen.findByRole('button', { name: '측정 중 (5/65)' })).toBeDisabled();
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(true);
    expect(screen.getByText('진행 중 5/65')).toBeInTheDocument();
  });
});
