import { QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';
import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './components/AuthProvider';
import { Layout } from './components/Layout';
import { RequireAuth } from './components/RequireAuth';
import { useAuth } from './hooks/useAuth';
import { AdminUsersPage } from './pages/AdminUsersPage';
import { AssignmentDetailPage } from './pages/AssignmentDetailPage';
import { AssignmentFormPage } from './pages/AssignmentFormPage';
import { AssignmentListPage } from './pages/AssignmentListPage';
import { DashboardPage } from './pages/DashboardPage';
import { EvalReportPage } from './pages/EvalReportPage';
import { LoginPage } from './pages/LoginPage';
import { ReviewDetailPage } from './pages/ReviewDetailPage';
import { ReviewQueuePage } from './pages/ReviewQueuePage';
import { SubmissionDetailPage } from './pages/SubmissionDetailPage';
import { SubmissionListPage } from './pages/SubmissionListPage';
import { createQueryClient } from './utils/queryClient';
import { homePathFor, ROUTER_FUTURE } from './utils/routes';

function HomeRedirect() {
  const { user } = useAuth();
  return <Navigate to={user ? homePathFor(user.role) : '/login'} replace />;
}

function NotFound() {
  return (
    <section>
      <h1>페이지를 찾을 수 없습니다</h1>
      <Link to="/">처음으로</Link>
    </section>
  );
}

/** 화면 경로 (설계서 화면 흐름도 S01~S13 중 M2 범위) */
export function AppRoutes() {
  const instructor = ['INSTRUCTOR', 'ADMIN'] as const;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<HomeRedirect />} />
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/assignments"
          element={
            <RequireAuth>
              <AssignmentListPage />
            </RequireAuth>
          }
        />
        <Route
          path="/assignments/new"
          element={
            <RequireAuth roles={[...instructor]}>
              <AssignmentFormPage />
            </RequireAuth>
          }
        />
        <Route
          path="/assignments/:id"
          element={
            <RequireAuth>
              <AssignmentDetailPage />
            </RequireAuth>
          }
        />
        <Route
          path="/assignments/:id/edit"
          element={
            <RequireAuth roles={[...instructor]}>
              <AssignmentFormPage />
            </RequireAuth>
          }
        />
        <Route
          path="/submissions"
          element={
            <RequireAuth>
              <SubmissionListPage />
            </RequireAuth>
          }
        />
        <Route
          path="/submissions/:id"
          element={
            <RequireAuth>
              <SubmissionDetailPage />
            </RequireAuth>
          }
        />
        <Route
          path="/dashboard"
          element={
            <RequireAuth roles={[...instructor]}>
              <DashboardPage />
            </RequireAuth>
          }
        />
        <Route
          path="/reviews"
          element={
            <RequireAuth roles={[...instructor]}>
              <ReviewQueuePage />
            </RequireAuth>
          }
        />
        <Route
          path="/reviews/:id"
          element={
            <RequireAuth roles={[...instructor]}>
              <ReviewDetailPage />
            </RequireAuth>
          }
        />
        <Route
          path="/eval"
          element={
            <RequireAuth roles={[...instructor]}>
              <EvalReportPage />
            </RequireAuth>
          }
        />
        <Route
          path="/admin/users"
          element={
            <RequireAuth roles={['ADMIN']}>
              <AdminUsersPage />
            </RequireAuth>
          }
        />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  const [queryClient] = useState(createQueryClient);
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter future={ROUTER_FUTURE}>
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
