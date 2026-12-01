import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import type { Role } from '../types/api';

interface Props {
  roles?: Role[];
  children: ReactNode;
}

/**
 * 로그인하지 않았으면 로그인 화면으로, 역할이 맞지 않으면 안내 문구를 보여 줍니다.
 * 화면 가드는 편의 기능이며 실제 권한 검사는 서버가 합니다. (코딩 규칙 7.7)
 */
export function RequireAuth({ roles, children }: Props) {
  const { user } = useAuth();
  const location = useLocation();

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  if (roles && !roles.includes(user.role)) {
    return (
      <p className="alert" role="alert">
        이 화면을 볼 권한이 없습니다.
      </p>
    );
  }
  return <>{children}</>;
}
