# CLAUDE.md

이 저장소에서 Claude Code(AI 코딩 도구)가 작업할 때 따르는 안내입니다. 사람 개발자에게도 같은 규칙이 적용됩니다.

## 프로젝트

교육기관용 프로그래밍 실습 자동 채점 및 피드백 에이전트. 학생의 Java·C·C++ 코드를 Docker 샌드박스에서 채점하고, 실행 결과를 근거로 한 AI 피드백을 검증(원본 데이터 대조 → 사람 확인 → 정확도 측정)한 뒤 공개합니다.

- 백엔드: FastAPI + SQLAlchemy 2 + SQLite(WAL), Python 3.13 — `backend/`
- 워커: 채점 → 피드백 생성·검증 → 정확도 측정을 순서대로 처리 — `backend/app/worker/`
- 프론트엔드: React 18 + TypeScript + TanStack Query — `frontend/`
- 샌드박스: gcc + Temurin JDK 이미지와 채점 드라이버 — `sandbox/`
- 설계 문서·보고서: `docs/`, 생성 스크립트 `build/`

## 반드시 지킬 것

1. **점수와 AI를 분리합니다.** 점수는 테스트 판정만으로 계산합니다. AI 피드백은 점수에 관여하지 않습니다.
2. **AI 피드백은 검증 후 공개합니다.** `FeedbackVerifier`(형식·진단·근거·유출)를 통과하지 못한 피드백은 학생에게 보이지 않습니다. 정확도를 올리려고 검증 규칙을 느슨하게 바꾸지 않습니다.
3. **AI에 히든 테스트 내용과 모범 답안을 주지 않습니다.** `build_context()`가 만든 `FeedbackContext`만 프롬프트에 씁니다.
4. **가상 데이터만 씁니다.** 실제 개인정보·기관 자료를 넣지 않습니다.
5. **비밀값은 `backend/.env`에만 둡니다.** API 키·JWT 비밀키를 코드, 로그, 커밋, 문서에 쓰지 않습니다(`.env`는 Git 제외).
6. **계층 의존 규칙을 지킵니다.** api → services → domain ← infra. 구현체 조립은 `app/bootstrap.py`(Composition Root)에서만 합니다. `lint-imports`로 검사합니다.
7. 세부 규칙은 [코딩_규칙.md](코딩_규칙.md)를 따릅니다.

## 자주 쓰는 명령

```powershell
# 전체 실행 (웹 http://localhost:8080)
docker compose up --build -d
docker compose exec api python -m seed

# 전체 검사: ruff, mypy, import-linter, pytest, ESLint, Prettier, tsc, vitest
.\scripts\check.ps1

# 실제 Docker 샌드박스 테스트(Docker Desktop 필요)
cd backend; .\.venv\Scripts\python.exe -m pytest -m external

# 재채점과 AI 정확도 측정
docker compose exec worker python -m app.worker.regrade --all
docker compose exec worker python -m app.worker.evaluate

# 문서 생성 (build/ 폴더)
npm run all; npm run report
```

## 확장 지점

- **새 AI 생성기**: `app/infra/ai/`에 `FeedbackGenerator` 구현 1개를 추가하고 `bootstrap.feedback_generators()`에서 고릅니다. 프롬프트는 `prompt.py`를 공유하며, 바꾸면 `PROMPT_VERSION`을 올립니다.
- **새 검증 규칙**: `services/feedback_verifier.py`에 `VerificationRule` 구현을 추가하고 `DEFAULT_RULES`에 넣습니다.
- **새 채점 실행기·언어**: `CodeRunner` 구현 또는 `sandbox/judge.py`의 `SOURCE_FILE`·`COMPILE_CMD`·`run_command`를 고칩니다.
- **새 저장소 기능**: `domain/ports.py`의 Protocol에 메서드를 추가하고 `infra/db/repositories/`에서 구현합니다. 스키마를 바꾸면 Alembic 마이그레이션을 추가합니다.

## 작업 방식

- `main` 브랜치에서만 작업합니다(별도 브랜치 없음). 커밋은 검사(`check.ps1`)를 통과한 뒤에 하고, 푸시는 사용자가 합니다.
- 커밋 메시지: `type: 한국어 제목`, 본문에 `진행한 작업`·`다음 작업`과 관련 FR/NFR ID를 적습니다.
- 테스트는 `conftest.py`가 환경 변수를 고정하므로 개발자 `.env`의 실제 AI 키를 쓰지 않습니다. 실제 외부 시스템을 부르는 테스트에는 `@pytest.mark.external`을 붙입니다.
- AI 활용 내역은 `build/ai_report_data.js`에 이어 붙이고 `npm run report`로 보고서를 다시 만듭니다.
