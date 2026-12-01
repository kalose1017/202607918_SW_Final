import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, type ChangeEvent, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { submitCode } from '../api/submissions';
import type { Language } from '../types/api';
import { errorMessage, LANGUAGE_LABELS } from '../utils/format';

const MAX_SOURCE_LENGTH = 65_536;
const ACCEPT_EXTENSIONS = '.java,.c,.h,.cpp,.cc,.cxx,.hpp,.txt';

interface Props {
  assignmentId: number;
  languages: Language[];
}

/** 코드 제출 폼(S03): 언어 선택, 코드 입력 또는 파일 불러오기 */
export function SubmitForm({ assignmentId, languages }: Props) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [language, setLanguage] = useState<Language>(languages[0] ?? 'JAVA');
  const [source, setSource] = useState('');
  const [error, setError] = useState<string | null>(null);

  const submit = useMutation({
    mutationFn: () => submitCode(assignmentId, { language, source_code: source }),
    onSuccess: async (created) => {
      await queryClient.invalidateQueries({ queryKey: ['assignment', assignmentId] });
      await queryClient.invalidateQueries({ queryKey: ['assignments'] });
      await queryClient.invalidateQueries({ queryKey: ['submissions'] });
      navigate(`/submissions/${created.id}`);
    },
    onError: (e) => setError(errorMessage(e)),
  });

  const handleFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    const text = await file.text();
    if (text.length > MAX_SOURCE_LENGTH) {
      setError(`파일이 너무 큽니다. ${MAX_SOURCE_LENGTH.toLocaleString()}자 이하로 제출해 주세요.`);
      return;
    }
    setError(null);
    setSource(text);
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (!source.trim()) {
      setError('코드를 입력해 주세요.');
      return;
    }
    setError(null);
    submit.mutate();
  };

  return (
    <form className="form" onSubmit={handleSubmit}>
      <div className="row">
        <label className="inline">
          언어
          <select value={language} onChange={(e) => setLanguage(e.target.value as Language)}>
            {languages.map((l) => (
              <option key={l} value={l}>
                {LANGUAGE_LABELS[l]}
              </option>
            ))}
          </select>
        </label>
        <label className="inline">
          파일 불러오기
          <input type="file" accept={ACCEPT_EXTENSIONS} onChange={(e) => void handleFile(e)} />
        </label>
      </div>
      <label>
        코드
        <textarea
          className="code"
          rows={16}
          value={source}
          onChange={(e) => setSource(e.target.value)}
          maxLength={MAX_SOURCE_LENGTH}
          spellCheck={false}
          placeholder={language === 'JAVA' ? 'public class Main { ... }' : 'int main(void) { ... }'}
        />
      </label>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      <div className="row">
        <button type="submit" className="button" disabled={submit.isPending}>
          {submit.isPending ? '제출 중…' : '제출'}
        </button>
        <span className="muted small">{source.length.toLocaleString()}자</span>
      </div>
    </form>
  );
}
