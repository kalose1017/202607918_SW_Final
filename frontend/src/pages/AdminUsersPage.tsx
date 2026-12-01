import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { createUser, enrollStudent, listEnrollments, listUsers } from '../api/admin';
import { listCourses } from '../api/auth';
import { QueryStatus } from '../components/QueryStatus';
import type { Role, UserCreate } from '../types/api';
import { errorMessage, formatDateTime, ROLE_LABELS } from '../utils/format';

const EMPTY_USER: UserCreate = { username: '', name: '', role: 'STUDENT', password: '' };

function CreateUserForm() {
  const queryClient = useQueryClient();
  const [value, setValue] = useState<UserCreate>(EMPTY_USER);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const create = useMutation({
    mutationFn: () => createUser(value),
    onSuccess: async (user) => {
      setMessage({ ok: true, text: `${user.username} 계정을 만들었습니다.` });
      setValue(EMPTY_USER);
      await queryClient.invalidateQueries({ queryKey: ['admin-users'] });
    },
    onError: (e) => setMessage({ ok: false, text: errorMessage(e) }),
  });

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    create.mutate();
  };

  return (
    <form className="form card" onSubmit={handleSubmit}>
      <h2>가상 사용자 추가</h2>
      <div className="grid2">
        <label>
          아이디 (영문 소문자·숫자·_)
          <input
            value={value.username}
            onChange={(e) => setValue({ ...value, username: e.target.value })}
            pattern="[a-z0-9_]{3,50}"
            required
          />
        </label>
        <label>
          이름
          <input
            value={value.name}
            onChange={(e) => setValue({ ...value, name: e.target.value })}
            placeholder="가상 학생 21"
            required
          />
        </label>
        <label>
          역할
          <select
            value={value.role}
            onChange={(e) => setValue({ ...value, role: e.target.value as Role })}
          >
            {(Object.keys(ROLE_LABELS) as Role[]).map((role) => (
              <option key={role} value={role}>
                {ROLE_LABELS[role]}
              </option>
            ))}
          </select>
        </label>
        <label>
          비밀번호 (8자 이상)
          <input
            type="password"
            value={value.password}
            onChange={(e) => setValue({ ...value, password: e.target.value })}
            minLength={8}
            autoComplete="new-password"
            required
          />
        </label>
      </div>
      {message && (
        <p className={message.ok ? 'notice' : 'alert'} role={message.ok ? 'status' : 'alert'}>
          {message.text}
        </p>
      )}
      <button type="submit" className="button" disabled={create.isPending}>
        추가
      </button>
    </form>
  );
}

function EnrollForm() {
  const queryClient = useQueryClient();
  const courses = useQuery({ queryKey: ['courses'], queryFn: listCourses });
  const students = useQuery({
    queryKey: ['admin-users', 'STUDENT'],
    queryFn: () => listUsers('STUDENT'),
  });
  const [courseId, setCourseId] = useState(0);
  const [studentId, setStudentId] = useState(0);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const selectedCourse = courseId || courses.data?.[0]?.id || 0;
  const enrolled = useQuery({
    queryKey: ['enrollments', selectedCourse],
    queryFn: () => listEnrollments(selectedCourse),
    enabled: selectedCourse > 0,
  });
  const enroll = useMutation({
    mutationFn: () => enrollStudent(selectedCourse, studentId),
    onSuccess: async () => {
      setMessage({ ok: true, text: '수강 등록했습니다.' });
      await queryClient.invalidateQueries({ queryKey: ['enrollments', selectedCourse] });
    },
    onError: (e) => setMessage({ ok: false, text: errorMessage(e) }),
  });
  const enrolledIds = new Set(enrolled.data?.student_ids ?? []);
  const studentList = students.data?.items ?? [];

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (studentId) enroll.mutate();
  };

  return (
    <form className="form card" onSubmit={handleSubmit}>
      <h2>수강 등록</h2>
      <QueryStatus
        isLoading={courses.isLoading || students.isLoading}
        error={courses.error ?? students.error}
      >
        <div className="grid2">
          <label>
            과목
            <select value={selectedCourse} onChange={(e) => setCourseId(Number(e.target.value))}>
              {(courses.data ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.code} {c.title}
                </option>
              ))}
            </select>
          </label>
          <label>
            학생
            <select value={studentId} onChange={(e) => setStudentId(Number(e.target.value))}>
              <option value={0}>선택하세요</option>
              {studentList
                .filter((s) => !enrolledIds.has(s.id))
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.username} {s.name}
                  </option>
                ))}
            </select>
          </label>
        </div>
        <p className="muted small">현재 수강생 {enrolledIds.size}명</p>
      </QueryStatus>
      {message && (
        <p className={message.ok ? 'notice' : 'alert'} role={message.ok ? 'status' : 'alert'}>
          {message.text}
        </p>
      )}
      <button type="submit" className="button" disabled={!studentId || enroll.isPending}>
        등록
      </button>
    </form>
  );
}

export function AdminUsersPage() {
  const [role, setRole] = useState<Role | ''>('');
  const users = useQuery({
    queryKey: ['admin-users', role || 'all'],
    queryFn: () => listUsers(role || undefined),
  });
  const items = users.data?.items ?? [];

  return (
    <section>
      <h1>사용자·수강 관리</h1>
      <p className="muted small">모든 계정은 시드로 만든 가상 데이터입니다.</p>
      <div className="grid2 top">
        <CreateUserForm />
        <EnrollForm />
      </div>
      <section className="card">
        <div className="row between">
          <h2>사용자 목록</h2>
          <label className="inline">
            역할
            <select value={role} onChange={(e) => setRole(e.target.value as Role | '')}>
              <option value="">전체</option>
              {(Object.keys(ROLE_LABELS) as Role[]).map((r) => (
                <option key={r} value={r}>
                  {ROLE_LABELS[r]}
                </option>
              ))}
            </select>
          </label>
        </div>
        <QueryStatus
          isLoading={users.isLoading}
          error={users.error}
          isEmpty={items.length === 0}
          emptyText="사용자가 없습니다."
          onRetry={() => void users.refetch()}
        >
          <table className="table">
            <thead>
              <tr>
                <th>ID</th>
                <th>아이디</th>
                <th>이름</th>
                <th>역할</th>
                <th>만든 날</th>
              </tr>
            </thead>
            <tbody>
              {items.map((u) => (
                <tr key={u.id}>
                  <td>{u.id}</td>
                  <td>{u.username}</td>
                  <td>{u.name}</td>
                  <td>{ROLE_LABELS[u.role]}</td>
                  <td>{formatDateTime(u.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {users.data && users.data.total > items.length && (
            <p className="muted small">
              전체 {users.data.total}명 중 {items.length}명을 표시합니다.
            </p>
          )}
        </QueryStatus>
      </section>
    </section>
  );
}
