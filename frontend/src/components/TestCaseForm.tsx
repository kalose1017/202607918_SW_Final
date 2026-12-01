import { useState, type FormEvent } from 'react';
import type { TestCaseCreate } from '../types/api';

const EMPTY_TEST_CASE: TestCaseCreate = {
  name: '',
  input_data: '',
  expected_output: '',
  weight: 10,
  is_hidden: false,
};

interface Props {
  initial?: TestCaseCreate;
  submitLabel: string;
  isSubmitting: boolean;
  onSubmit: (value: TestCaseCreate) => void;
  onCancel?: () => void;
}

export function TestCaseForm({ initial, submitLabel, isSubmitting, onSubmit, onCancel }: Props) {
  const [value, setValue] = useState<TestCaseCreate>(initial ?? EMPTY_TEST_CASE);

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    onSubmit(value);
  };

  return (
    <form className="form compact" onSubmit={handleSubmit}>
      <div className="grid2">
        <label>
          이름
          <input
            value={value.name}
            onChange={(e) => setValue({ ...value, name: e.target.value })}
            maxLength={100}
            required
          />
        </label>
        <label>
          배점
          <input
            type="number"
            min={1}
            max={1000}
            value={value.weight}
            onChange={(e) => setValue({ ...value, weight: Number(e.target.value) })}
            required
          />
        </label>
      </div>
      <div className="grid2">
        <label>
          입력
          <textarea
            rows={3}
            value={value.input_data}
            onChange={(e) => setValue({ ...value, input_data: e.target.value })}
          />
        </label>
        <label>
          기대 출력
          <textarea
            rows={3}
            value={value.expected_output}
            onChange={(e) => setValue({ ...value, expected_output: e.target.value })}
            required
          />
        </label>
      </div>
      <label className="check">
        <input
          type="checkbox"
          checked={value.is_hidden}
          onChange={(e) => setValue({ ...value, is_hidden: e.target.checked })}
        />
        히든 테스트케이스 (학생에게 입력·기대 출력을 보여 주지 않음)
      </label>
      <div className="row">
        <button type="submit" className="button" disabled={isSubmitting}>
          {submitLabel}
        </button>
        {onCancel && (
          <button type="button" className="button secondary" onClick={onCancel}>
            취소
          </button>
        )}
      </div>
    </form>
  );
}
