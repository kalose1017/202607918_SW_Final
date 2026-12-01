import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { createAssignment, getAssignment, updateAssignment } from '../api/assignments';
import { listCourses } from '../api/auth';
import { QueryStatus } from '../components/QueryStatus';
import type {
  AssignmentFields,
  AssignmentInstructorRead,
  CourseRead,
  Language,
} from '../types/api';
import { errorMessage, isoToLocalInput, LANGUAGE_LABELS, localInputToIso } from '../utils/format';

const ALL_LANGUAGES: Language[] = ['JAVA', 'C', 'CPP'];

interface FormValue extends Omit<AssignmentFields, 'due_at' | 'reference_solution'> {
  course_id: number;
  due_local: string;
  reference_solution: string;
}

function initialValue(courses: CourseRead[], existing?: AssignmentInstructorRead): FormValue {
  if (existing) {
    return {
      course_id: existing.course_id,
      title: existing.title,
      description: existing.description,
      languages: existing.languages,
      time_limit_ms: existing.time_limit_ms,
      memory_limit_mb: existing.memory_limit_mb,
      max_attempts: existing.max_attempts,
      due_local: isoToLocalInput(existing.due_at),
      review_mode: existing.review_mode,
      reference_solution: existing.reference_solution ?? '',
    };
  }
  return {
    course_id: courses[0]?.id ?? 0,
    title: '',
    description: '',
    languages: ['JAVA'],
    time_limit_ms: 2000,
    memory_limit_mb: 256,
    max_attempts: 10,
    due_local: '',
    review_mode: 'AUTO',
    reference_solution: '',
  };
}

function toFields(value: FormValue): AssignmentFields {
  return {
    title: value.title.trim(),
    description: value.description,
    languages: value.languages,
    time_limit_ms: value.time_limit_ms,
    memory_limit_mb: value.memory_limit_mb,
    max_attempts: value.max_attempts,
    due_at: localInputToIso(value.due_local),
    review_mode: value.review_mode,
    reference_solution: value.reference_solution.trim() ? value.reference_solution : null,
  };
}

function AssignmentForm({
  courses,
  existing,
}: {
  courses: CourseRead[];
  existing?: AssignmentInstructorRead;
}) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [value, setValue] = useState<FormValue>(() => initialValue(courses, existing));
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () =>
      existing
        ? updateAssignment(existing.id, toFields(value))
        : createAssignment({ ...toFields(value), course_id: value.course_id, test_cases: [] }),
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ['assignments'] });
      await queryClient.invalidateQueries({ queryKey: ['assignment', saved.id] });
      navigate(`/assignments/${saved.id}`);
    },
    onError: (e) => setError(errorMessage(e)),
  });

  const toggleLanguage = (language: Language) => {
    const languages = value.languages.includes(language)
      ? value.languages.filter((l) => l !== language)
      : [...value.languages, language];
    setValue({ ...value, languages });
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (value.languages.length === 0) {
      setError('허용 언어를 하나 이상 선택해 주세요.');
      return;
    }
    setError(null);
    save.mutate();
  };

  const number = (key: 'time_limit_ms' | 'memory_limit_mb' | 'max_attempts') => ({
    type: 'number',
    value: value[key],
    onChange: (e: { target: { value: string } }) =>
      setValue({ ...value, [key]: Number(e.target.value) }),
    required: true,
  });

  return (
    <form className="form card" onSubmit={handleSubmit}>
      <label>
        과목
        <select
          value={value.course_id}
          onChange={(e) => setValue({ ...value, course_id: Number(e.target.value) })}
          disabled={Boolean(existing)}
        >
          {courses.map((c) => (
            <option key={c.id} value={c.id}>
              {c.code} {c.title}
            </option>
          ))}
        </select>
      </label>
      <label>
        제목
        <input
          value={value.title}
          onChange={(e) => setValue({ ...value, title: e.target.value })}
          maxLength={200}
          required
        />
      </label>
      <label>
        설명
        <textarea
          rows={6}
          value={value.description}
          onChange={(e) => setValue({ ...value, description: e.target.value })}
        />
      </label>
      <fieldset>
        <legend>허용 언어</legend>
        {ALL_LANGUAGES.map((language) => (
          <label key={language} className="check">
            <input
              type="checkbox"
              checked={value.languages.includes(language)}
              onChange={() => toggleLanguage(language)}
            />
            {LANGUAGE_LABELS[language]}
          </label>
        ))}
      </fieldset>
      <div className="grid3">
        <label>
          시간 제한(ms)
          <input {...number('time_limit_ms')} min={100} max={10000} />
        </label>
        <label>
          메모리 제한(MB)
          <input {...number('memory_limit_mb')} min={16} max={1024} />
        </label>
        <label>
          최대 제출 횟수
          <input {...number('max_attempts')} min={1} max={100} />
        </label>
      </div>
      <div className="grid2">
        <label>
          마감 일시 (비우면 마감 없음)
          <input
            type="datetime-local"
            value={value.due_local}
            onChange={(e) => setValue({ ...value, due_local: e.target.value })}
          />
        </label>
        <label>
          AI 피드백 검토 방식
          <select
            value={value.review_mode}
            onChange={(e) =>
              setValue({ ...value, review_mode: e.target.value === 'ALL' ? 'ALL' : 'AUTO' })
            }
          >
            <option value="AUTO">검증 통과 시 자동 공개</option>
            <option value="ALL">모든 피드백을 교수가 검토</option>
          </select>
        </label>
      </div>
      <label>
        모범 답안 (학생에게 보이지 않으며 정답 유출 검사에 사용)
        <textarea
          rows={6}
          className="code"
          value={value.reference_solution}
          onChange={(e) => setValue({ ...value, reference_solution: e.target.value })}
        />
      </label>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      <div className="row">
        <button type="submit" className="button" disabled={save.isPending}>
          {existing ? '저장' : '과제 만들기'}
        </button>
        <Link
          to={existing ? `/assignments/${existing.id}` : '/assignments'}
          className="button secondary"
        >
          취소
        </Link>
      </div>
      {!existing && (
        <p className="muted small">테스트케이스는 과제를 만든 뒤 상세 화면에서 추가합니다.</p>
      )}
    </form>
  );
}

export function AssignmentFormPage() {
  const params = useParams();
  const editId = params.id ? Number(params.id) : null;
  const courses = useQuery({ queryKey: ['courses'], queryFn: listCourses });
  const existing = useQuery({
    queryKey: ['assignment', editId],
    queryFn: () => getAssignment(editId ?? 0),
    enabled: editId !== null,
  });
  const detail = existing.data?.view === 'instructor' ? existing.data : undefined;
  const isLoading = courses.isLoading || (editId !== null && existing.isLoading);

  return (
    <section>
      <h1>{editId ? '과제 수정' : '새 과제'}</h1>
      <QueryStatus
        isLoading={isLoading}
        error={courses.error ?? existing.error}
        isEmpty={(courses.data ?? []).length === 0}
        emptyText="담당 과목이 없어 과제를 만들 수 없습니다."
      >
        {courses.data && (editId === null || detail) && (
          <AssignmentForm courses={courses.data} existing={detail} />
        )}
      </QueryStatus>
    </section>
  );
}
