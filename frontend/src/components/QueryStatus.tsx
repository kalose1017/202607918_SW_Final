import type { ReactNode } from 'react';
import { errorMessage } from '../utils/format';

interface Props {
  isLoading: boolean;
  error: unknown;
  isEmpty?: boolean;
  emptyText?: string;
  onRetry?: () => void;
  children: ReactNode;
}

/** 로딩·오류·빈 목록 상태를 한 가지 방식으로 보여 줍니다. (코딩 규칙 7.6) */
export function QueryStatus({ isLoading, error, isEmpty, emptyText, onRetry, children }: Props) {
  if (isLoading) {
    return (
      <p className="muted" role="status">
        불러오는 중입니다…
      </p>
    );
  }
  if (error) {
    return (
      <div className="alert" role="alert">
        <span>{errorMessage(error)}</span>
        {onRetry && (
          <button type="button" className="button secondary" onClick={onRetry}>
            다시 시도
          </button>
        )}
      </div>
    );
  }
  if (isEmpty) {
    return <p className="muted">{emptyText ?? '표시할 항목이 없습니다.'}</p>;
  }
  return <>{children}</>;
}
