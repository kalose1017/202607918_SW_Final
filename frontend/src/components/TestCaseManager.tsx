import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { addTestCase, deleteTestCase, updateTestCase } from '../api/assignments';
import type { TestCaseCreate, TestCaseRead } from '../types/api';
import { errorMessage } from '../utils/format';
import { TestCaseForm } from './TestCaseForm';

interface Props {
  assignmentId: number;
  cases: TestCaseRead[];
}

/** 교수용 테스트케이스 관리(S09): 추가, 수정, 삭제 */
export function TestCaseManager({ assignmentId, cases }: Props) {
  const queryClient = useQueryClient();
  const [editingId, setEditingId] = useState<number | null>(null);
  const [isAdding, setIsAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = () => queryClient.invalidateQueries({ queryKey: ['assignment', assignmentId] });
  const handlers = {
    onError: (e: unknown) => setError(errorMessage(e)),
  };

  const add = useMutation({
    mutationFn: (value: TestCaseCreate) => addTestCase(assignmentId, value),
    ...handlers,
    onSuccess: async () => {
      setIsAdding(false);
      setError(null);
      await refresh();
    },
  });
  const update = useMutation({
    mutationFn: ({ id, value }: { id: number; value: TestCaseCreate }) =>
      updateTestCase(assignmentId, id, value),
    ...handlers,
    onSuccess: async () => {
      setEditingId(null);
      setError(null);
      await refresh();
    },
  });
  const remove = useMutation({
    mutationFn: (id: number) => deleteTestCase(assignmentId, id),
    ...handlers,
    onSuccess: async () => {
      setError(null);
      await refresh();
    },
  });

  const handleDelete = (testCase: TestCaseRead) => {
    if (window.confirm(`'${testCase.name}' 테스트케이스를 삭제할까요?`)) {
      remove.mutate(testCase.id);
    }
  };

  return (
    <section className="card">
      <div className="row between">
        <h2>테스트케이스</h2>
        {!isAdding && (
          <button type="button" className="button" onClick={() => setIsAdding(true)}>
            테스트케이스 추가
          </button>
        )}
      </div>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {isAdding && (
        <TestCaseForm
          submitLabel="추가"
          isSubmitting={add.isPending}
          onSubmit={(value) => add.mutate(value)}
          onCancel={() => setIsAdding(false)}
        />
      )}
      {cases.length === 0 && <p className="muted">등록된 테스트케이스가 없습니다.</p>}
      <ul className="cases">
        {cases.map((c) =>
          editingId === c.id ? (
            <li key={c.id}>
              <TestCaseForm
                initial={c}
                submitLabel="저장"
                isSubmitting={update.isPending}
                onSubmit={(value) => update.mutate({ id: c.id, value })}
                onCancel={() => setEditingId(null)}
              />
            </li>
          ) : (
            <li key={c.id} className="case">
              <div className="row between">
                <strong>
                  {c.name} {c.is_hidden && <span className="badge closed">히든</span>}
                </strong>
                <span className="muted small">배점 {c.weight}</span>
              </div>
              <div className="grid2">
                <pre aria-label={`${c.name} 입력`}>{c.input_data || '(입력 없음)'}</pre>
                <pre aria-label={`${c.name} 기대 출력`}>{c.expected_output}</pre>
              </div>
              <div className="row">
                <button
                  type="button"
                  className="button secondary"
                  onClick={() => setEditingId(c.id)}
                >
                  수정
                </button>
                <button
                  type="button"
                  className="button danger"
                  onClick={() => handleDelete(c)}
                  disabled={remove.isPending}
                >
                  삭제
                </button>
              </div>
            </li>
          ),
        )}
      </ul>
    </section>
  );
}
