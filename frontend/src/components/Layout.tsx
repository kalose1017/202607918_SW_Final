import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { ROLE_LABELS } from '../utils/format';

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className="shell">
      <header className="topbar">
        <Link to="/" className="brand">
          AI 자동 채점·피드백
        </Link>
        {user && (
          <nav className="nav" aria-label="주 메뉴">
            {user.role !== 'ADMIN' && <NavLink to="/assignments">과제</NavLink>}
            {user.role === 'STUDENT' && <NavLink to="/submissions">제출 이력</NavLink>}
            {user.role === 'INSTRUCTOR' && <NavLink to="/submissions">제출 현황</NavLink>}
            {user.role !== 'STUDENT' && <NavLink to="/dashboard">대시보드</NavLink>}
            {user.role !== 'STUDENT' && <NavLink to="/reviews">피드백 검토</NavLink>}
            {user.role !== 'STUDENT' && <NavLink to="/eval">AI 정확도</NavLink>}
            {user.role === 'ADMIN' && (
              <>
                <NavLink to="/assignments">전체 과제</NavLink>
                <NavLink to="/admin/users">사용자·수강</NavLink>
              </>
            )}
          </nav>
        )}
        {user && (
          <div className="who">
            <span>
              {user.name} ({ROLE_LABELS[user.role]})
            </span>
            <button type="button" className="button secondary" onClick={handleLogout}>
              로그아웃
            </button>
          </div>
        )}
      </header>
      <main className="app">
        <Outlet />
      </main>
    </div>
  );
}
