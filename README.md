# AI 기반 프로그래밍 실습 자동 채점·피드백 시스템

학생이 Java·C·C++ 코드를 제출하면 격리된 Docker 샌드박스에서 자동 채점하고, AI가 오류 원인과 단계별 힌트를 만들어 줍니다.
AI 피드백은 **원본 데이터 대조(자동 검증) → 사람 확인(교수 검토) → 정확도 측정** 세 단계 검증을 거친 뒤에만 학생에게 공개됩니다.
점수는 테스트 결과만으로 정하며 AI는 점수에 관여하지 않습니다.

> 모든 사용자·과목·제출물은 시드 스크립트로 만든 **가상 데이터**입니다. 실제 개인정보나 기관 자료는 쓰지 않습니다.

## 목차
1. [주요 기능](#1-주요-기능)
2. [구성](#2-구성)
3. [빠른 시작 (Docker)](#3-빠른-시작-docker)
4. [가상 데이터와 계정](#4-가상-데이터와-계정)
5. [사용 방법](#5-사용-방법)
6. [AI API 연결 (Claude 또는 Gemini)](#6-ai-api-연결-claude-또는-gemini)
7. [로컬 개발 (Docker 없이)](#7-로컬-개발-docker-없이)
8. [테스트와 품질 검사](#8-테스트와-품질-검사)
9. [폴더 구조](#9-폴더-구조)
10. [문제 해결](#10-문제-해결)
11. [보안·한계](#11-보안한계)
12. [관련 문서](#12-관련-문서)

---

## 1. 주요 기능

| 역할 | 기능 |
|---|---|
| 학생 | 과제 조회(공개 테스트만), 코드 제출(에디터·파일), 채점 진행 상황 자동 갱신, 테스트별 결과(히든 테스트는 통과 여부만), AI 피드백(원인·근거·힌트 단계별 펼침), 제출 이력 |
| 교수 | 과제·테스트케이스 관리, 제출 현황, AI 피드백 검토(승인·수정 후 승인·반려), 대시보드(점수·오류 유형 분포, 테스트별 통과율), 성적 CSV, AI 정확도 리포트 |
| 관리자 | 가상 사용자 추가, 수강 등록, 전체 과제·통계 조회 |

**AI 검증 장치**
- **원본 데이터 대조**: 피드백이 인용한 근거(오류 메시지·코드 줄·테스트)가 실제 채점 로그와 코드에 그대로 있는지, 진단한 오류 유형이 채점 결과와 맞는지, 모범 답안이 새어 나가지 않는지 자동으로 검사합니다. 실패하면 이유를 알려 주며 다시 생성하고, 계속 실패하면 규칙 기반 안내로 대체합니다.
- **사람 확인**: 신뢰도가 낮거나 전수 검토로 설정한 과제의 피드백은 교수가 승인해야 공개됩니다. 모든 검토 이력이 남습니다.
- **정확도 측정**: 정답 레이블이 붙은 평가 세트 65건으로 진단 정확도·근거 인용 정확도·정답 유출률을 재고, 목표(80% / 95% / 2%) 달성 여부와 실행 이력을 비교합니다.

## 2. 구성

```text
 브라우저 ──▶ web (nginx, React)  ──/api──▶ api (FastAPI) ──▶ SQLite (/data/app.db, WAL)
                                                                 ▲
                         worker (채점·피드백·정확도 측정) ────────┘
                           │  제출마다 일회용 컨테이너 생성
                           ▼
                     sandbox 이미지 (gcc 14, JDK 21) — 네트워크 없음, 권한 없는 사용자, 자원 제한
```

- **api**: 인증(JWT), 과제·제출·검토·통계·측정 API. 시작할 때 DB 마이그레이션을 자동 적용합니다.
- **worker**: 제출 큐를 처리합니다. 우선순위는 채점 → AI 피드백 → 정확도 측정입니다.
- **sandbox**: 학생 코드를 실행하는 전용 이미지입니다. `docker compose up` 때 함께 만들어집니다.

## 3. 빠른 시작 (Docker)

### 준비물
- **Docker Desktop** (실행 중이어야 합니다)
- 디스크 여유 약 3GB (샌드박스 이미지에 컴파일러와 JDK가 들어 있습니다)

### 실행
PowerShell에서 프로젝트 폴더로 이동한 뒤 차례로 실행합니다.

1. 설정 파일을 만듭니다.
```powershell
Copy-Item backend\.env.example backend\.env
```

2. `backend\.env`의 `JWT_SECRET`을 32자 이상의 임의 문자열로 바꿉니다. 아래 명령으로 만들 수 있습니다.
```powershell
-join ((48..57) + (65..90) + (97..122) | Get-Random -Count 48 | ForEach-Object { [char]$_ })
```

3. 컨테이너를 빌드하고 실행합니다(처음에는 몇 분 걸립니다).
```powershell
docker compose up --build -d
```

4. 가상 데이터를 넣습니다.
```powershell
docker compose exec api python -m seed
```

5. 브라우저에서 **http://localhost:8080** 을 엽니다. API 문서는 http://localhost:8000/api/docs 에 있습니다.

시드를 넣으면 시드 제출물 105건이 대기 상태로 들어가고, 워커가 실제 샌드박스로 채점한 뒤 피드백을 만듭니다(약 3~4분).
진행 상황은 다음 명령으로 볼 수 있습니다.
```powershell
docker compose logs -f worker
```

### 중지와 초기화
```powershell
docker compose down
```
데이터까지 모두 지우려면 `-v`를 붙입니다.
```powershell
docker compose down -v
```
데이터를 처음 상태로 되돌리려면(컨테이너 실행 중):
```powershell
docker compose exec api python -m seed --reset
```

## 4. 가상 데이터와 계정

**모든 계정의 비밀번호: `password1234`** (개발용 샘플)

| 아이디 | 역할 | 비고 |
|---|---|---|
| `admin01` | 관리자 | 사용자·수강 관리 |
| `prof01` | 교수 | CS101 가상 프로그래밍 실습 담당 |
| `prof02` | 교수 | CS102 가상 자료구조 실습 담당 |
| `student01` ~ `student20` | 학생 | CS101 수강(20명), 11~20번은 CS102도 수강 |
| `eval01` | 학생 | 평가 세트 제출물 소유자(수강하지 않으며 통계에서 제외) |

**과제 (CS101, 모두 2027-01-15 23:59 KST 마감, 최대 5회 제출)**

| 과제 | 기본 언어 | 허용 언어 | 테스트(히든) | 검토 방식 |
|---|---|---|---|---|
| 두 수의 합 | Java | Java, C, C++ | 6 (4) | 자동 공개 |
| 팩토리얼 | Java | Java | 7 (5) | 자동 공개 |
| 배열의 최댓값 | C | C, C++ | 6 (4) | 자동 공개 |
| 문자열 뒤집기 | C | C | 6 (4) | 자동 공개 |
| 소수의 개수 | C++ | C++ | 6 (4) | **전수 검토** |

**제출물**
- 데모 제출 40건: 학생별로 모범 답안이나 오류를 심은 코드를 1회씩 제출한 상태입니다.
- **평가 세트 65건**: 과제마다 오류 13종을 심은 코드(컴파일 오류 20, 오답 29, 런타임 오류 11, 시간 초과 5)입니다. 각각 오류 유형·원인·근거 레이블이 붙어 있으며, 레이블은 실제 샌드박스 채점 결과와 일치하는지 테스트로 확인합니다.

시드는 여러 번 실행해도 같은 데이터를 다시 만들지 않습니다(멱등). `APP_ENV=prod`에서는 실행을 거부합니다.

## 5. 사용 방법

### 학생 (예: `student02`)
1. **과제** 메뉴에서 과제를 고르면 설명, 제한, 공개 테스트케이스가 보입니다.
2. 언어를 고르고 코드를 입력하거나 **파일 불러오기**로 소스 파일을 넣은 뒤 **제출**합니다. Java는 `public class Main`으로 작성합니다.
3. 결과 화면이 채점이 끝날 때까지 자동으로 갱신됩니다. 테스트별 판정과 점수, 컴파일 오류가 표시됩니다.
4. 아래 **피드백**에서 원인과 근거를 보고, 힌트를 한 단계씩 펼칩니다. 배지로 출처(AI 작성·자동 검증 통과, 교수 확인, 자동 생성 기본 안내)를 알 수 있습니다.
5. **제출 이력**에서 지난 제출을 다시 볼 수 있습니다.

### 교수 (예: `prof01`)
1. **과제**에서 과제를 만들고, 상세 화면에서 테스트케이스(공개·히든, 배점)를 관리합니다. 모범 답안은 학생에게 보이지 않으며 정답 유출 검사에만 쓰입니다.
2. **피드백 검토**에서 검토 대기 피드백을 열어 코드·결과·피드백·검증 결과를 보고 승인, 수정 후 승인, 반려합니다.
3. **대시보드**에서 과제별 통계를 보고 **성적 CSV**를 내려받습니다(학생별 최고점 기준).
4. **AI 정확도**에서 **정확도 측정 실행**을 누르면 워커가 평가 세트 65건을 측정합니다. 실행 이력에서 모델·프롬프트 버전별 결과를 비교합니다.

### 관리자 (`admin01`)
- **사용자·수강**에서 가상 사용자를 추가하고 과목에 수강 등록합니다.

## 6. AI API 연결 (Claude 또는 Gemini)

API 키가 없으면 규칙 기반 생성기가 피드백을 만듭니다(채점 로그에서 근거를 직접 뽑습니다).
AI 생성기는 **Claude**와 **Google Gemini** 두 가지를 지원하며, 둘 다 같은 프롬프트와 같은 검증 파이프라인을 거칩니다.

1. `backend\.env`에 키를 넣습니다. Gemini는 Google AI Studio에서 무료 등급 키를 발급받을 수 있습니다.
   ```text
   ANTHROPIC_API_KEY=발급받은-Claude-키
   GEMINI_API_KEY=발급받은-Gemini-키
   FEEDBACK_GENERATOR=gemini
   ```
2. 워커를 다시 만듭니다.
```powershell
docker compose up -d --force-recreate worker
```
3. 이미 만든 피드백을 새 생성기로 다시 만들려면 전체를 재채점합니다(피드백도 새로 생성됩니다).
```powershell
docker compose exec worker python -m app.worker.regrade --all
```

| 설정 | 기본값 | 설명 |
|---|---|---|
| `FEEDBACK_GENERATOR` | `auto` | `auto`(Claude 키 → Gemini 키 → 규칙 기반 순), `rule`, `claude`, `gemini` |
| `CLAUDE_MODEL` / `CLAUDE_EFFORT` | `claude-opus-5-5` / `medium` | Claude 모델과 사고 깊이 |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini 모델(무료 등급에서 사용 가능한 모델) |
| `FEEDBACK_MAX_ATTEMPTS` | `2` | 검증 실패 시 생성 시도 횟수 |
| `FEEDBACK_CONFIDENCE_THRESHOLD` | `0.7` | 이보다 낮으면 교수 검토 |

- AI에는 가상 데이터만 보내며, 히든 테스트 내용과 모범 답안은 보내지 않습니다.
- 피드백 1건당 1~2회, 정확도 측정 1회당 65회 호출합니다. Claude는 유료(크레딧 필요)이고, Gemini 무료 등급은 분당·일일 요청 한도가 있어 과부하(503)·한도(429) 때 잠시 기다렸다가 다시 시도합니다.
- Gemini 무료 등급에 보낸 내용은 Google이 서비스 개선에 쓸 수 있습니다(이 시스템은 가상 데이터만 보냅니다).

## 7. 로컬 개발 (Docker 없이)

Python 3.13과 Node.js 22가 필요합니다. Docker가 없으면 채점은 **가짜 채점기**(`GRADER=fake`, 실제로 실행하지 않음)로 동작합니다.

백엔드 설치(처음 한 번, `backend` 폴더에서):
```powershell
py -3.13 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```
DB 준비와 시드:
```powershell
.\.venv\Scripts\python.exe -m seed
```
API 서버(터미널 1):
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --reload
```
워커(터미널 2):
```powershell
.\.venv\Scripts\python.exe -m app.worker.main
```
프론트엔드(터미널 3, `frontend` 폴더에서) → http://localhost:5173
```powershell
npm ci; npm run dev
```

로컬에서 실제 샌드박스로 채점하려면 `sandbox` 이미지를 만들고(`docker build -t sw-final-sandbox:latest sandbox`) `backend\.env`에 `GRADER=docker`를 넣습니다.

## 8. 테스트와 품질 검사

전체 검사(포맷·린트·타입·계층 의존 규칙·백엔드/프론트엔드 테스트):
```powershell
.\scripts\check.ps1
```
실제 Docker 샌드박스 테스트(격리, 모범 답안 100점, 평가 세트 레이블 65건, 재현성 10회, 악성 코드 차단, 시나리오 S-03):
```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest -m external
```
평가 세트 정확도 측정을 명령줄에서 바로 실행:
```powershell
docker compose exec worker python -m app.worker.evaluate
```

| 구분 | 내용 |
|---|---|
| 백엔드 | pytest(단위·통합·시나리오 S-01~S-04), 커버리지 리포트, ruff, mypy, import-linter |
| 프론트엔드 | vitest + Testing Library, ESLint, Prettier, TypeScript |
| CI | GitHub Actions: 백엔드, 프론트엔드, 샌드박스(external) 세 작업 |

## 9. 폴더 구조

```text
backend/
  app/
    api/        라우터, 요청·응답 스키마, 인증 의존성
    services/   유스케이스(제출, 채점, 피드백·검증, 검토, 통계, 정확도 측정)
    domain/     엔티티, 열거형, 포트(인터페이스), 피드백 컨텍스트
    infra/      SQLite 저장소, Docker 샌드박스, Claude·Gemini·규칙 기반 생성기, 보안
    worker/     워커 루프, 재채점·정확도 측정 명령
    bootstrap.py  구현체 조립(Composition Root)
  alembic/      DB 마이그레이션
  seed/         가상 데이터와 평가 세트
  tests/        단위·통합·시나리오·샌드박스 테스트
frontend/src/   pages, components, api, hooks, types, utils
sandbox/        채점 이미지(Dockerfile)와 컨테이너 안 채점 드라이버(judge.py)
docs/           요구사항 정의서, 시스템 설계서, 클래스 다이어그램, AI 활용 보고서
build/          문서·다이어그램 생성 스크립트
scripts/        check.ps1
```

## 10. 문제 해결

| 증상 | 해결 |
|---|---|
| `failed to connect to the docker API` | Docker Desktop을 실행하고 고래 아이콘이 준비될 때까지 기다립니다. |
| 포트 8000/8080 사용 중 | 사용 중인 프로그램을 끄거나 `docker-compose.yml`의 `ports` 왼쪽 숫자를 바꿉니다. |
| 제출이 계속 "대기 중" | `docker compose logs worker`로 워커 상태를 확인합니다. Docker Desktop이 꺼져 있으면 채점이 "시스템 오류"가 되며, 켠 뒤 `python -m app.worker.regrade`로 다시 채점합니다. |
| `jwt_secret은 32자 이상` 오류 | `backend\.env`의 `JWT_SECRET`을 32자 이상으로 바꿉니다. |
| 로그인이 자꾸 풀림 | 토큰은 탭을 닫으면 사라지고(sessionStorage), 60분 뒤 만료됩니다(`JWT_EXPIRE_MINUTES`). |
| 샌드박스 이미지 빌드 실패 | 공식 gcc·Temurin 이미지를 Docker Hub에서 받으므로 Docker Hub 접속이 필요합니다(패키지 저장소 접속은 필요 없음). |

## 11. 보안·한계

- 학생 코드는 제출마다 일회용 컨테이너에서 실행합니다. 네트워크 없음, 권한 없는 사용자(uid 10001), 모든 capability 제거, 권한 상승 금지, 프로세스 64개·메모리·CPU·시간·파일 크기 제한을 겁니다.
- 워커는 샌드박스를 만들기 위해 Docker 엔진(`docker.sock`)에 접근합니다. 이 권한은 워커에만 있고 샌드박스에는 없지만, 워커가 침해되면 호스트에 큰 권한을 갖게 되므로 운영 환경에서는 별도 채점 서버나 rootless Docker를 권장합니다.
- 워커는 하나만 띄우는 구성을 기준으로 합니다. 채점 큐는 여러 워커가 동시에 처리해도 안전하지만, 피드백 생성은 같은 건을 두 번 만들 수 있습니다.
- SQLite 단일 파일 DB를 씁니다(WAL 모드). 대규모 동시 사용에는 서버형 DB가 맞습니다.
- 표절 검사(FR-29), 이의 신청(FR-28), 사용자 비활성화(FR-03 일부)는 이번 범위에서 제외했습니다.

## 12. 관련 문서

| 문서 | 위치 |
|---|---|
| 요구사항 정의서 | [docs/요구사항_정의서.docx](docs/요구사항_정의서.docx) |
| 시스템 설계서 | [docs/시스템_설계서.docx](docs/시스템_설계서.docx) |
| 클래스 다이어그램 | [docs/클래스_다이어그램.png](docs/클래스_다이어그램.png) |
| AI 활용 로그 및 검증 보고서 | [docs/AI_활용_로그_및_검증_보고서.docx](docs/AI_활용_로그_및_검증_보고서.docx) |
| 코딩 규칙 | [코딩_규칙.md](코딩_규칙.md) |
| 문서 생성 가이드 | [문서_생성_가이드.md](문서_생성_가이드.md) |
