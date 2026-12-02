const path = require("path");
const L = require("./lib");
const { P, H1, H2, H3, bullets, numbered, table, kv, img, caption, spacer, mono, section, cover, build } = L;

const IMG = (f) => path.join(__dirname, "..", "img", f);
const TITLE = "시스템 설계서";
const SUB = "교육기관용 프로그래밍 실습 자동 채점 및 피드백 에이전트";

// ───────── 아키텍처 스타일 평가 매트릭스 (점수 1~5) ─────────
const criteria = [
  ["보안·격리 용이성", 25],
  ["구현·운영 단순성", 25],
  ["이식성·시연 용이성", 20],
  ["확장 용이성", 15],
  ["SQLite 적합성", 15],
];
const cands = [
  ["A. 계층형 + 비동기 워커\n(모듈러 모놀리스)", [4, 4, 5, 3, 5]],
  ["B. 마이크로서비스", [5, 1, 2, 5, 2]],
  ["C. 서버리스(FaaS)", [3, 2, 2, 4, 1]],
  ["D. 단일 동기 모놀리스\n(워커 없음)", [1, 5, 5, 1, 5]],
];
const score = (s) => s.reduce((a, v, i) => a + v * criteria[i][1], 0) / 5; // 100점 환산
const matrixRows = criteria.map(([n, w], i) => [n, `${w}`, ...cands.map((c) => `${c[1][i]}`)]);
matrixRows.push(["합계 (100점 환산)", "100", ...cands.map((c) => `**${score(c[1]).toFixed(0)}**`)]);

// ───────────── 본문 ─────────────
const s1 = [];
s1.push(H1("1. 개요"));
s1.push(H2("1.1 목적과 범위"));
s1.push(P("이 문서는 요구사항 정의서(v1.1)를 구현 가능한 구조로 옮긴 시스템 설계서입니다. 아키텍처 스타일의 선택 근거, 품질 속성의 목표·달성·검증 방법, 4+1 관점의 뷰, 데이터(ERD), 화면 흐름, AI 검증 장치, 보안 설계를 다룹니다. 클래스 수준의 상세 설계와 SOLID 점검은 별도 산출물인 「클래스 다이어그램(PNG)」을 따릅니다."));
s1.push(H2("1.2 설계 원칙"));
s1.push(...numbered([
  "**점수와 설명의 분리**: 점수는 결정론적 채점(테스트 판정)만으로 정하고, AI는 설명만 생성합니다. AI 오류가 성적에 영향을 주지 않습니다.",
  "**격리 우선**: 학생 코드는 신뢰하지 않습니다. 모든 실행은 일회용 샌드박스에서만 이뤄집니다.",
  "**검증 후 공개**: AI 피드백은 원본 데이터 대조와 필요 시 사람 확인을 통과한 뒤에만 학생에게 보입니다.",
  "**교체 가능한 어댑터**: 언어 러너, AI 생성기, 검증 규칙, 저장소를 인터페이스 뒤에 두어 확장과 테스트를 쉽게 합니다.",
  "**가상 데이터 전용**: 모든 데이터는 시드 스크립트로 만든 가상 데이터이며 외부 API에도 가상 데이터만 전송합니다.",
]));
s1.push(H2("1.3 참조 문서"));
s1.push(...bullets(["요구사항 정의서 v1.1 (요구사항_정의서.docx)", "클래스 다이어그램 (클래스_다이어그램.png)"]));

s1.push(H1("2. 아키텍처 스타일 선택 근거"));
s1.push(H2("2.1 후보 스타일"));
s1.push(table([2200, 2300, 2263, 2263], ["후보", "개요", "장점", "단점"], [
  ["A. 계층형 + 비동기 워커", "API·서비스·도메인·인프라 계층으로 나누고, 채점은 큐를 읽는 별도 워커 프로세스가 맡습니다.", "단순하고 시연이 쉽습니다. SQLite 단일 쓰기 경로와 맞습니다. 채점 지연이 API에 영향을 주지 않습니다.", "단일 노드 중심이라 대규모 확장에는 한계가 있습니다."],
  ["B. 마이크로서비스", "인증, 과제, 채점, AI, 검토를 독립 서비스로 분리합니다.", "독립 배포와 확장에 유리합니다.", "서비스 간 통신, 분산 데이터, 운영 부담이 큽니다. SQLite와 맞지 않습니다."],
  ["C. 서버리스(FaaS)", "요청마다 함수가 실행됩니다.", "운영 부담이 작고 유휴 비용이 없습니다.", "컨테이너 샌드박스 실행과 장시간 컴파일, 파일 기반 DB에 부적합합니다."],
  ["D. 단일 동기 모놀리스", "API 요청 안에서 채점까지 동기로 처리합니다.", "가장 단순합니다.", "제출 폭주 시 API가 막히고, 악성 코드가 API 프로세스에 영향을 줄 수 있습니다."],
], { bold: [0], size: 17 }));
s1.push(H2("2.2 평가 매트릭스"));
s1.push(P("평가 기준과 가중치는 요구사항의 제약(C-03 SQLite, NFR-01 보안, NFR-08 설치 용이성)에서 도출했습니다. 점수는 1~5점(높을수록 유리)이며 가중 합계를 100점으로 환산했습니다.", { size: 20 }));
s1.push(table([2400, 900, 1431, 1431, 1431, 1433], ["평가 기준", "가중치", ...cands.map((c) => c[0])], matrixRows, { center: [1, 2, 3, 4, 5], bold: [0], size: 17 }));
s1.push(spacer(100));
s1.push(H2("2.3 선택 결과: 계층형 + 큐 기반 비동기 워커 + 파이프-필터"));
s1.push(P("후보 A가 가장 높은 점수를 얻어 **계층형(Layered) 모듈러 모놀리스**를 기본으로 하고, 두 가지 스타일을 결합합니다."));
s1.push(...bullets([
  "**큐 기반 비동기 워커**: 제출은 SQLite의 제출 테이블을 작업 큐로 사용해 즉시 접수하고, 별도 워커가 채점과 AI 처리를 맡습니다. 제출 폭주와 긴 컴파일 시간이 API 응답에 영향을 주지 않습니다.",
  "**파이프-필터(AI 검증 파이프라인)**: 스키마 검사 → 근거 대조 → 정답 유출 검사 → 신뢰도 판정을 필터 체인으로 구성합니다. 새 검증 규칙은 필터 하나를 추가하는 것으로 확장합니다.",
  "**포트-어댑터(의존성 역전)**: 도메인 계층이 정의한 인터페이스(저장소, 언어 러너, 피드백 생성기, 검증 규칙)를 인프라 계층이 구현합니다. 새 언어나 다른 AI 모델, 다른 DB로의 교체가 쉽습니다.",
]));
s1.push(H3("트레이드오프와 완화책"));
s1.push(table([3000, 6026], ["위험·한계", "완화책"], [
  ["단일 노드 확장 한계", "워커 컨테이너를 늘려 채점 처리량을 확장합니다. 저장소를 포트로 분리했으므로 필요 시 PostgreSQL로 교체할 수 있습니다."],
  ["SQLite 동시 쓰기 제약", "WAL 모드, 짧은 트랜잭션, 쓰기는 API와 워커의 단일 경로로 제한합니다. 작업 선점은 원자적 UPDATE로 처리합니다."],
  ["워커의 Docker 소켓 권한", "워커 컨테이너만 Docker Engine에 접근하게 하고, 샌드박스 컨테이너에는 소켓을 마운트하지 않습니다. 운영 환경에서는 rootless Docker 또는 별도 채점 호스트를 권장합니다."],
  ["외부 AI API 장애·지연", "타임아웃과 재시도, 규칙 기반 폴백 피드백을 둡니다. AI 장애가 채점 점수에 영향을 주지 않습니다."],
], { bold: [0] }));

s1.push(H1("3. 품질 속성 목표·달성·검증"));
s1.push(P("요구사항 정의서의 비기능 요구사항을 품질 속성 시나리오로 구체화하고, 달성 방법(아키텍처 전술)과 검증 방법을 연결했습니다.", { size: 20 }));
s1.push(table([700, 1200, 2000, 3126, 2000], ["ID", "품질 속성", "목표 (측정 가능)", "달성 방법 (아키텍처 전술)", "검증 방법"], [
  ["QA-01", "보안\n(격리)\nNFR-01", "악성 시나리오 6종 100% 차단, 호스트 영향 0건", "실행당 일회용 컨테이너, --network none, --read-only, tmpfs, --memory, --cpus, --pids-limit, 비루트 UID, 타임아웃 강제 종료, 출력 크기 제한", "악성 코드 자동화 테스트(fork bomb, 무한 루프, /etc/passwd 읽기, 외부 호출, 메모리 폭주, 대용량 출력)"],
  ["QA-02", "성능\nNFR-02,03", "단일 채점 p95 15초 이하, 20건 동시 90초 이하, API p95 500ms 이하", "비동기 큐와 병렬 워커, 사전 빌드된 샌드박스 이미지, 테스트케이스 단위 타임아웃, 인덱스 설계", "20건 동시 제출 부하 스크립트와 응답 시간 측정 리포트"],
  ["QA-03", "신뢰성\n(재현성)\nNFR-04", "동일 코드 10회 채점 결과 100% 일치", "결정론적 채점, 고정 이미지 버전, 로케일·타임존·난수 시드 고정, 점수 산정에서 AI 배제", "10회 반복 채점 비교 테스트"],
  ["QA-04", "복구성\nNFR-11", "워커 장애 후 5분 내 작업 재큐잉", "RUNNING 타임아웃과 하트비트, 재큐잉, 멱등한 결과 저장, WAL 모드", "워커 강제 종료 시나리오 테스트"],
  ["QA-05", "AI 정확성·안전성\nNFR-05", "진단 80% 이상, 근거 인용 95% 이상, 정답 유출 2% 이하", "구조화 출력, 근거 인용 의무화, 근거 대조 검증, 정답 유출 검사, 사람 확인, 폴백", "평가 세트 60건 이상 자동 측정 리포트, 교수 승인·수정률 모니터링"],
  ["QA-06", "변경 용이성\nNFR-09", "새 언어 추가 시 수정 파일 3개 이하, 새 검증 규칙은 파일 1개 추가", "포트-어댑터, 전략 패턴(LanguageRunner), 검증 규칙 레지스트리, 계층 간 의존 규칙", "의존 방향 린트(import-linter), 'Python 러너 추가' 실습으로 수정 파일 수 측정"],
  ["QA-07", "사용성\nNFR-07", "제출까지 3클릭 이내, 결과 화면에서 원인·힌트 확인", "역할별 단순 화면 흐름, 상태 폴링 표시, 단계별 힌트 펼침", "시나리오 기반 점검 체크리스트, 소규모 사용성 점검"],
  ["QA-08", "이식성·감사성\nNFR-08,10", "명령 한 번으로 구동, AI 이력 100% 추적", "컨테이너화(docker compose), 환경 변수 설정, 시드 스크립트, 피드백·검토 이력 테이블", "클린 환경 설치 테스트, 샘플 10건 추적 점검"],
], { center: [0], bold: [1], size: 16 }));

// ───────── 4+1 ─────────
const s2 = [];
s2.push(H1("4. 4+1 뷰 아키텍처"));
s2.push(P("Kruchten의 4+1 모델에 따라 논리·프로세스·개발·물리 뷰를 시나리오 뷰가 묶는 구조로 설명합니다. 5개 뷰를 모두 작성했습니다."));
s2.push(table([1500, 1900, 2800, 2826], ["뷰", "주요 이해관계자", "관심사", "표현 방법"], [
  ["시나리오 뷰 (+1)", "전체", "핵심 시나리오로 다른 뷰를 검증", "유스케이스 다이어그램, 시나리오 표"],
  ["논리 뷰", "개발자, 설계자", "기능 구성과 책임, 계층 구조", "계층·컴포넌트 다이어그램, 클래스 다이어그램"],
  ["프로세스 뷰", "개발자, 운영자", "동시성, 비동기 흐름, 상태 전이", "시퀀스 다이어그램, 상태 표"],
  ["개발 뷰", "개발자, 형상 관리자", "코드 구조, 모듈 의존, 빌드", "디렉터리 구조, 의존 규칙 표"],
  ["물리 뷰", "운영자, 시연 담당", "배치, 네트워크, 환경", "배치 다이어그램, 노드 표"],
], { bold: [0] }));

s2.push(H2("4.1 시나리오 뷰"));
s2.push(P("유스케이스 다이어그램은 요구사항 정의서 3.1절(그림 1)에 있습니다. 아래 네 가지 핵심 시나리오로 나머지 뷰의 타당성을 검증합니다."));
s2.push(table([700, 2000, 3626, 2700], ["ID", "시나리오", "흐름 요약", "검증하는 설계 요소"], [
  ["S-01", "정상 제출과 AI 피드백", "제출 → 큐 → 샌드박스 채점 → AI 생성 → 자동 검증 통과 → 공개 → 학생 조회", "비동기 워커, 결정론적 채점, 검증 파이프라인(프로세스 뷰)"],
  ["S-02", "검증 실패 후 교수 검토", "근거 대조 실패 → 재생성 → 신뢰도 낮음 → 검토 큐 → 교수 수정·승인 → 공개", "사람 확인 단계, 피드백 상태 전이"],
  ["S-03", "악성 코드 제출", "무한 루프·fork bomb·파일 읽기 시도 → 제한 초과로 강제 종료 → TLE/RE 판정", "샌드박스 격리, 자원 제한(물리·논리 뷰)"],
  ["S-04", "마감 직전 제출 폭주", "20건 동시 제출 → 즉시 접수(202) → 워커가 순차·병렬 처리", "큐 기반 비동기 처리, SQLite WAL"],
], { center: [0], bold: [1], size: 17 }));

// 논리 뷰 (가로)
const sLogical = [];
sLogical.push(H2("4.2 논리 뷰"));
sLogical.push(img(IMG("logical_view.png"), 1000, 560, "논리 뷰"));
sLogical.push(caption("그림 1. 논리 뷰 — 5개 계층과 컴포넌트, 채점 워커"));

const s3 = [];
s3.push(P("계층은 위에서 아래로만 의존하며, 서비스 계층은 도메인 계층의 포트에만 의존합니다. 인프라 계층이 포트를 구현해 주입합니다(의존성 역전). 클래스 수준의 관계와 SOLID 점검은 「클래스 다이어그램」을 참조합니다."));
s3.push(table([1700, 2300, 5026], ["계층", "컴포넌트", "책임"], [
  ["표현", "학생·교수·관리자 화면, API 클라이언트, 인증 상태", "역할별 화면 제공, JWT 보관과 라우트 가드, 서버 오류의 사용자 친화적 표시"],
  ["API", "auth·assignments·submissions·feedback/review·eval 라우터, RBAC 의존성", "요청 검증(Pydantic), 인증·권한 확인, 서비스 호출, 응답 변환"],
  ["응용 서비스", "AssignmentService, SubmissionService, GradingService, FeedbackService, FeedbackVerifier, ReviewService, EvaluationService", "유스케이스 단위의 업무 흐름. 채점·피드백·검증·검토·평가를 서비스별로 분리(SRP)"],
  ["도메인", "엔티티(User, Assignment, TestCase, Submission, TestResult, Feedback, Review), 포트(SubmissionRepository, LanguageRunner, FeedbackGenerator, VerificationRule)", "업무 규칙과 상태 전이, 외부 의존이 없는 인터페이스 정의"],
  ["인프라", "SQLite 저장소, DockerSandbox, Java·Gcc 러너, Claude·규칙 기반 생성기, 근거·유출 검증 규칙, 시드 로더", "포트 구현과 외부 시스템 연동"],
  ["워커(프로세스)", "GradingWorker", "큐 폴링, 채점 → AI 피드백 생성 → 검증 → 결과 저장의 오케스트레이션"],
], { bold: [0], size: 17 }));

// 프로세스 뷰 (가로)
const sProc = [];
sProc.push(H2("4.3 프로세스 뷰"));
sProc.push(img(IMG("sequence_view.png"), 1000, 560, "프로세스 뷰"));
sProc.push(caption("그림 2. 프로세스 뷰 — 제출·채점·AI 피드백·검토 시퀀스"));

const s4 = [];
s4.push(H3("제출·피드백 상태 전이"));
s4.push(table([1700, 3300, 4026], ["대상", "상태 흐름", "설명"], [
  ["Submission", "QUEUED → RUNNING → GRADED\n(RUNNING → ERROR → QUEUED 재시도)", "워커가 QUEUED를 원자적으로 선점해 RUNNING으로 바꿉니다. 시스템 오류는 ERROR로 기록하고 재시도 횟수 내에서 재큐잉합니다."],
  ["Feedback", "PENDING → VERIFIED\nPENDING → NEEDS_REVIEW → APPROVED / REJECTED\nPENDING → FALLBACK / UNAVAILABLE", "VERIFIED와 APPROVED만 학생에게 공개합니다. REJECTED·검증 반복 실패는 폴백 또는 'AI 피드백 불가'로 대체합니다."],
], { bold: [0], size: 17 }));
s4.push(spacer(80));
s4.push(H3("동시성·비동기 설계"));
s4.push(...bullets([
  "**작업 선점**: `UPDATE submissions SET status='RUNNING' WHERE id=(SELECT id ... WHERE status='QUEUED' ORDER BY submitted_at LIMIT 1)`처럼 한 문장으로 선점해 중복 채점을 막습니다.",
  "**SQLite 동시성**: WAL 모드로 읽기와 쓰기를 병행하고, 쓰기 트랜잭션은 짧게 유지하며 busy_timeout을 설정합니다.",
  "**장애 복구**: RUNNING 상태가 제한 시간(예: 5분)을 넘으면 감시 루틴이 QUEUED로 되돌립니다. 결과 저장은 멱등하게 구현합니다.",
  "**폴링**: 학생 화면은 2~3초 간격으로 제출 상태를 조회합니다(SSE·WebSocket은 향후 개선).",
]));

s4.push(H2("4.4 개발 뷰"));
s4.push(P("저장소는 백엔드, 프론트엔드, 샌드박스 이미지, 문서로 나눕니다. 백엔드는 계층별 패키지로 구성하고 의존 방향을 도구로 강제합니다."));
[
  "202607918_SW_Final/",
  "├─ backend/",
  "│  ├─ app/",
  "│  │  ├─ api/          라우터, 요청·응답 스키마, 인증 의존성",
  "│  │  ├─ services/     Grading·Feedback·Review·Evaluation 서비스",
  "│  │  ├─ domain/       엔티티, 포트(인터페이스)",
  "│  │  ├─ infra/",
  "│  │  │  ├─ db/        SQLite 저장소, 마이그레이션",
  "│  │  │  ├─ sandbox/   DockerSandbox, Java·Gcc 러너",
  "│  │  │  └─ ai/        Claude·규칙 기반 생성기, 검증 규칙",
  "│  │  └─ worker/       GradingWorker (큐 폴링)",
  "│  ├─ seed/            가상 데이터 생성 스크립트",
  "│  ├─ eval/            평가 세트, 정확도 측정 스크립트",
  "│  └─ tests/           단위·통합·악성 코드 시나리오 테스트",
  "├─ frontend/           React(Vite), src/pages · components · api",
  "├─ sandbox/            Dockerfile (jdk + gcc 채점 이미지)",
  "├─ docs/               요구사항, 설계서, 클래스 다이어그램",
  "└─ docker-compose.yml  web · api · worker · data 볼륨",
].forEach((l) => s4.push(mono(l)));
s4.push(spacer(120));
s4.push(table([2200, 3413, 3413], ["패키지", "의존 가능", "의존 금지"], [
  ["api", "services, domain", "infra 직접 호출"],
  ["services", "domain(포트)", "api, infra 구체 클래스"],
  ["domain", "표준 라이브러리만", "api, services, infra"],
  ["infra", "domain(포트 구현)", "api, services"],
  ["worker", "services, infra(조립)", "api"],
], { bold: [0], size: 17 }));
s4.push(spacer(100));
s4.push(table([2200, 6826], ["영역", "기술 (제안)"], [
  ["프론트엔드", "React, Vite, TypeScript, React Router, Monaco Editor, 차트 라이브러리"],
  ["백엔드", "FastAPI, Uvicorn, Pydantic, SQLAlchemy(또는 sqlite3), PyJWT, passlib(bcrypt)"],
  ["워커·샌드박스", "Python 워커, docker SDK, jdk·gcc가 들어 있는 채점 전용 이미지"],
  ["AI", "Anthropic SDK(Claude), 구조화 JSON 출력, 프롬프트 버전 관리"],
  ["테스트·품질", "pytest, vitest, import-linter, 부하 테스트 스크립트"],
  ["배포", "Docker Compose(web·api·worker), 데이터 볼륨"],
], { bold: [0], size: 17 }));

// 물리 뷰 (가로)
const sPhys = [];
sPhys.push(H2("4.5 물리 뷰"));
sPhys.push(img(IMG("deployment_view.png"), 1000, 540, "물리 뷰"));
sPhys.push(caption("그림 3. 물리 뷰 — 배치 구조"));

const s5 = [];
s5.push(table([1800, 2800, 2000, 2426], ["노드", "구성", "프로토콜·포트", "비고"], [
  ["사용자 PC", "웹 브라우저(React SPA)", "HTTP :8080, REST :8000", "최신 Chrome·Edge"],
  ["web 컨테이너", "nginx로 정적 파일 서빙", "HTTP :8080", "빌드 산출물 포함"],
  ["api 컨테이너", "FastAPI + Uvicorn", "HTTP :8000", "인증, REST, 검토 API"],
  ["worker 컨테이너", "Python 채점 워커", "Docker SDK, HTTPS 443", "Docker Engine 접근 권한 보유"],
  ["data 볼륨", "app.db(SQLite, WAL)", "파일 I/O", "api와 worker가 공유"],
  ["sandbox 컨테이너", "jdk + gcc, 실행당 1회용", "—", "네트워크 차단, 읽기 전용, 자원 제한"],
  ["Claude API", "외부 AI 서비스", "HTTPS", "가상 데이터만 전송"],
], { bold: [0], size: 17 }));

s5.push(H1("5. 데이터 설계"));
s5.push(P("SQLite 스키마는 12개 테이블로 구성합니다. ERD는 다음 페이지에 있습니다. 텍스트로 읽기 쉽도록 테이블별 역할과 주요 제약을 먼저 정리합니다.", { size: 20 }));
s5.push(table([1800, 3200, 4026], ["테이블", "역할", "핵심 컬럼·제약"], [
  ["users", "학생·교수·관리자 계정", "username UNIQUE, role CHECK(STUDENT, INSTRUCTOR, ADMIN), password_hash"],
  ["courses", "과목", "code UNIQUE, instructor_id → users"],
  ["enrollments", "수강 관계(N:M 해소)", "PK(course_id, user_id)"],
  ["assignments", "과제와 채점 정책", "languages, time_limit_ms, memory_limit_mb, max_attempts, due_at, review_mode, reference_solution(모범 답안, 정답 유출 검사용, 학생 응답에 미포함)"],
  ["test_cases", "과제별 테스트케이스", "weight, is_hidden, expected_output"],
  ["submissions", "학생 제출과 상태·점수", "status CHECK(QUEUED, RUNNING, GRADED, ERROR), attempt_no, started_at(채점 시작 시각, 멈춘 작업 복구용)"],
  ["test_results", "테스트별 판정 결과", "verdict CHECK(AC, WA, CE, RE, TLE, MLE, OLE), time_ms, points"],
  ["feedbacks", "AI 피드백(버전별)", "content_json, confidence, verification_json, status CHECK(PENDING, VERIFIED, NEEDS_REVIEW, APPROVED, REJECTED, FALLBACK, UNAVAILABLE)"],
  ["reviews", "교수 검토 이력", "decision CHECK(APPROVE, EDIT_APPROVE, REJECT), edited_content"],
  ["eval_cases", "정답 레이블이 있는 평가 세트", "submission_id → submissions, expected_error_type, expected_root_cause"],
  ["eval_runs", "정확도 측정 실행 이력", "model, prompt_version, diagnosis/citation accuracy, leak_rate"],
  ["eval_results", "측정 실행별 케이스 결과", "diagnosis_correct, citation_valid, leaked"],
], { bold: [0], size: 16 }));
s5.push(spacer(100));
s5.push(H3("무결성·운영 규칙"));
s5.push(...bullets([
  "연결마다 `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`, `busy_timeout`을 설정합니다.",
  "상태·역할·판정 같은 열거형 컬럼은 CHECK 제약으로 허용 값을 제한합니다.",
  "인덱스: submissions(status, submitted_at), submissions(student_id, assignment_id), test_results(submission_id), feedbacks(status), feedbacks(submission_id, version).",
  "피드백은 덮어쓰지 않고 version을 올려 새 행으로 저장해 감사 추적을 유지합니다.",
  "시드 스크립트는 멱등하게 작성해 언제든 초기 상태로 되돌릴 수 있습니다.",
]));

// ERD (세로, 좁은 여백)
const sERD = [];
sERD.push(H2("5.1 ERD"));
sERD.push(img(IMG("erd.png"), 690, 930, "ERD"));
sERD.push(caption("그림 4. ERD — 12개 테이블과 관계 (1:N, 1:0..1)"));

// 화면 흐름도 (가로)
const sFlow = [];
sFlow.push(H1("6. 화면 설계"));
sFlow.push(H2("6.1 화면 흐름도"));
sFlow.push(img(IMG("screenflow.png"), 1000, 520, "화면 흐름도"));
sFlow.push(caption("그림 5. 화면 흐름도 — 역할별 스윔레인"));

const s6 = [];
s6.push(H2("6.2 화면 목록"));
s6.push(table([700, 1900, 1100, 3326, 2000], ["ID", "화면", "역할", "주요 구성 요소", "주요 API"], [
  ["S01", "로그인", "공통", "아이디·비밀번호 입력, 역할별 이동", "POST /api/auth/login"],
  ["S02", "과제 목록", "학생", "과제 카드, 마감일, 남은 제출 횟수", "GET /api/assignments"],
  ["S03", "과제 상세·코드 제출", "학생", "과제 설명, 공개 테스트케이스, 언어 선택, 코드 에디터, 제출 버튼", "GET /api/assignments/{id}, POST …/submissions"],
  ["S04", "채점 진행·결과", "학생", "상태 표시(대기·채점 중·완료), 테스트별 판정, 점수, 컴파일 오류", "GET /api/submissions/{id}"],
  ["S05", "AI 피드백 상세", "학생", "원인 요약, 단계별 힌트(펼침), 관련 개념, 'AI 작성·교수 확인' 배지", "GET /api/submissions/{id}"],
  ["S06", "제출 이력", "학생", "제출 목록, 점수 추이, 상태", "GET /api/submissions"],
  ["S07", "교수 대시보드", "교수", "제출 현황, 통과율, 오류 유형 분포, 검토 대기 수", "GET /api/stats/assignments/{id}"],
  ["S08", "과제 관리", "교수", "과제 생성·수정 폼, 제한 값, 검토 모드", "POST·PUT /api/assignments"],
  ["S09", "테스트케이스 관리", "교수", "입력·기대 출력, 가중치, 공개 여부", "POST /api/assignments/{id}/testcases"],
  ["S10", "AI 피드백 검토 큐", "교수", "검토 대기 목록, 검증 경고 표시, 신뢰도", "GET /api/reviews/queue"],
  ["S11", "검토 상세", "교수", "코드·로그·AI 피드백·검증 결과 병렬 표시, 승인·수정·반려", "POST /api/feedbacks/{id}/review"],
  ["S12", "AI 정확도 리포트", "교수", "지표 카드(진단·인용·유출·승인률), 실행 이력 비교, 측정 실행 버튼", "GET·POST /api/eval/runs"],
  ["S13", "사용자·가상 데이터 관리", "관리자", "사용자 목록, 시드·초기화 버튼", "POST /api/admin/seed"],
], { center: [0], bold: [1], size: 16 }));
s6.push(spacer(100));
s6.push(H3("화면 설계 원칙"));
s6.push(...bullets([
  "**AI 투명성**: AI가 작성한 피드백에는 'AI 작성' 배지를 붙이고, 교수가 확인한 경우 '교수 확인' 배지를 함께 표시합니다.",
  "**점수와 피드백 분리 표시**: 점수·판정(확정값)과 AI 피드백(참고 정보)을 시각적으로 구분합니다.",
  "**힌트 단계화**: 힌트 1(방향) → 2(원인 위치) → 3(수정 방법 설명) 순으로 학생이 직접 펼치게 해 학습 효과를 유지합니다.",
  "**검토 화면의 대조 보기**: 교수가 AI 주장과 원본 로그를 한 화면에서 대조할 수 있게 합니다.",
]));

s6.push(H1("7. API 설계 개요"));
s6.push(table([900, 3400, 3226, 1500], ["메서드", "경로", "설명", "권한"], [
  ["POST", "/api/auth/login", "로그인, JWT 발급", "공개"],
  ["GET", "/api/assignments", "과제 목록", "학생·교수"],
  ["POST·PUT", "/api/assignments[/{id}]", "과제 생성·수정", "교수"],
  ["POST", "/api/assignments/{id}/testcases", "테스트케이스 등록", "교수"],
  ["POST", "/api/assignments/{id}/submissions", "코드 제출(202 접수)", "학생"],
  ["GET", "/api/submissions/{id}", "채점 결과와 공개된 피드백", "본인·교수"],
  ["GET", "/api/submissions", "제출 이력", "본인·교수"],
  ["GET", "/api/reviews/queue", "검토 대기 피드백", "교수"],
  ["POST", "/api/feedbacks/{id}/review", "승인·수정 승인·반려", "교수"],
  ["GET", "/api/stats/assignments/{id}", "과제 통계", "교수"],
  ["POST·GET", "/api/eval/runs", "정확도 측정 실행·이력", "교수"],
  ["POST", "/api/admin/seed", "가상 데이터 시드·초기화", "관리자"],
], { center: [0], size: 16 }));

s6.push(H1("8. AI 검증 장치 설계"));
s6.push(H2("8.1 3중 검증 파이프라인"));
s6.push(table([1500, 3000, 2600, 1926], ["단계", "검증 내용", "실패 시 처리", "관련 요구사항"], [
  ["① 생성", "코드, 실제 stdout·stderr·diff, 과제 설명, 루브릭을 입력으로 구조화 JSON 피드백 생성", "API 오류는 재시도, 계속 실패 시 폴백", "FR-15"],
  ["② 형식 검증", "JSON 스키마, 필수 필드, 힌트 단계 수, 금지 표현 검사", "재생성(최대 N회)", "FR-15, 18"],
  ["③ 근거 대조\n(원본 데이터 대조)", "피드백의 evidence 인용(오류 메시지·줄 번호·테스트 이름·출력 조각)이 실제 로그·코드에 존재하는지 확인", "불일치 항목이 있으면 폐기 후 재생성", "FR-16"],
  ["④ 정답 유출 검사", "모범 답안과의 토큰·AST 유사도, 코드 블록 포함 여부 검사", "임계치 초과 시 차단, 힌트 수준을 낮춰 재생성", "FR-17"],
  ["⑤ 신뢰도 판정·라우팅", "검증 점수와 모델 자체 신뢰도 종합, 과제의 검토 모드 반영", "임계치 이상이면 VERIFIED, 아니면 NEEDS_REVIEW", "FR-19"],
  ["⑥ 사람 확인", "교수가 코드·로그·피드백·검증 결과를 대조해 승인·수정·반려", "반려 시 폴백 또는 'AI 피드백 불가'", "FR-19, 21"],
  ["⑦ 정확도 측정", "평가 세트로 ①~⑤를 재실행해 지표 계산, 프롬프트·모델 버전별 비교", "목표 미달 시 프롬프트·규칙 개선", "FR-22~24"],
], { bold: [0], size: 16 }));
s6.push(spacer(100));
s6.push(H2("8.2 피드백 출력 스키마(요약)"));
s6.push(table([2200, 6826], ["필드", "설명"], [
  ["error_type", "오류 유형(예: COMPILE_ERROR, WRONG_ANSWER, RUNTIME_ERROR, TIME_LIMIT)"],
  ["root_cause", "한두 문장의 근본 원인 요약"],
  ["evidence[]", "근거 인용 목록. 각 항목은 {type(log|code|test), quote, ref(줄 번호·테스트 이름)}"],
  ["hints[3]", "단계별 힌트. 1단계 방향, 2단계 원인 위치, 3단계 수정 방법 설명(정답 코드 금지)"],
  ["concepts[]", "관련 개념 키워드"],
  ["confidence", "0~1 사이 모델 자체 신뢰도"],
], { bold: [0], size: 17 }));
s6.push(spacer(100));
s6.push(H2("8.3 정확도 측정 지표"));
s6.push(table([2200, 4226, 2600], ["지표", "정의", "목표"], [
  ["원인 진단 정확도", "평가 세트에서 AI의 root_cause·error_type이 정답 레이블과 일치한 비율", "80% 이상"],
  ["근거 인용 정확도", "인용한 evidence 중 원본 로그·코드에 실제 존재하는 항목의 비율(환각률 = 1 − 정확도)", "95% 이상"],
  ["정답 유출률", "피드백이 모범 답안을 포함하거나 유사도 임계치를 넘은 비율", "2% 이하"],
  ["교수 승인률·수정률", "검토된 건 중 그대로 승인된 비율과 수정 후 승인된 비율(운영 중 품질 신호)", "승인률 추적, 목표 없음"],
], { bold: [0], size: 17 }));
s6.push(spacer(80));
s6.push(P("평가 세트는 가상 제출물에 정답·오답·컴파일 오류·런타임 오류·시간 초과·경계값 오류 등을 고르게 포함해 60건 이상으로 구성하고, 오류 유형별 정답 레이블을 사람이 작성합니다. 측정은 모델·프롬프트 버전이 바뀔 때마다 실행해 이력으로 비교합니다.", { size: 20 }));

s6.push(H1("9. 보안 설계"));
s6.push(H2("9.1 샌드박스 제한값"));
s6.push(table([2600, 2400, 4026], ["항목", "기본값(제안)", "목적"], [
  ["네트워크", "--network none", "외부 호출·데이터 유출 차단"],
  ["파일시스템", "--read-only + 쓰기용 tmpfs(/tmp, 크기 제한)", "호스트·이미지 변조 방지"],
  ["메모리", "--memory 256m (과제별 상향 가능)", "메모리 폭주 방지(MLE 판정)"],
  ["CPU", "--cpus 1", "자원 독점 방지"],
  ["프로세스 수", "--pids-limit 64", "fork bomb 방지"],
  ["사용자", "비루트 UID, no-new-privileges, 기본 seccomp", "권한 상승 방지"],
  ["실행 시간", "과제별 time_limit_ms + 컴파일 제한 시간, 초과 시 강제 종료", "무한 루프 방지(TLE 판정)"],
  ["출력 크기", "stdout·stderr 합계 1MB 제한", "대용량 출력 방지(OLE 판정)"],
  ["수명", "실행당 일회용 컨테이너, 종료 후 삭제", "제출 간 상태 공유 차단"],
], { bold: [0], size: 17 }));
s6.push(spacer(100));
s6.push(H2("9.2 위협과 대응"));
s6.push(table([3000, 6026], ["위협", "대응"], [
  ["악성 코드로 호스트 침해", "위 제한값 적용, 샌드박스에 Docker 소켓 미마운트, 채점 전용 이미지 사용"],
  ["히든 테스트케이스 유출", "학생 응답에서 히든 입력·기대 출력 제외, 통과 여부만 반환"],
  ["프롬프트 주입(학생 코드 내 지시문)", "코드를 데이터 영역으로 구분해 전달, 시스템 지시 우선, 출력 스키마·근거 대조로 이탈 차단"],
  ["AI의 모범 답안 유출", "정답 유출 검사, 힌트 단계 제한, 모범 답안은 AI 입력에서 필요한 범위로만 제공"],
  ["권한 우회", "JWT 검증, 역할 기반 접근 제어, 본인 소유 자원 검사"],
  ["비밀번호·키 노출", "비밀번호 해시 저장, API 키는 환경 변수로만 주입하고 저장소에 커밋하지 않음"],
], { bold: [0], size: 17 }));

s6.push(H1("10. 요구사항 추적성"));
s6.push(table([2000, 2600, 4426], ["요구사항 구분", "설계 요소", "근거 위치"], [
  ["인증·계정 (FR-01~03)", "auth 라우터, RBAC 의존성, users 테이블", "4.2 논리 뷰, 5장, 7장"],
  ["과제 (FR-04~06)", "AssignmentService, assignments·test_cases", "4.2, 5장, S08·S09"],
  ["제출 (FR-07~09)", "SubmissionService, submissions", "4.3 프로세스 뷰, S03·S06"],
  ["채점 (FR-10~14)", "GradingWorker, GradingService, LanguageRunner, DockerSandbox", "4.3, 4.5 물리 뷰, 9장"],
  ["AI 피드백 (FR-15~21)", "FeedbackService, FeedbackVerifier, ReviewService", "8장, 클래스 다이어그램"],
  ["정확도 측정 (FR-22~24)", "EvaluationService, eval_* 테이블", "8.3, 5장, S12"],
  ["분석·데이터 (FR-25~27)", "통계 API, 시드 로더", "6장, 7장"],
  ["품질 (NFR-01~11)", "품질 속성 시나리오 QA-01~08", "3장"],
], { bold: [0], size: 17 }));

s6.push(H1("11. 문서 이력"));
s6.push(table([1200, 1800, 6026], ["버전", "일자", "변경 내용"], [["1.0", "2026-11-30", "최초 작성"], ["1.1", "2026-11-30", "문서 문체를 존댓말로 통일하고 표지의 작성자 항목을 학번_이름으로 변경"], ["1.2", "2026-12-01", "구현(M1) 반영: ERD와 테이블 설명에 assignments.reference_solution, submissions.started_at 컬럼 추가"]], { center: [0, 1] }));

const coverChildren = cover(TITLE, SUB, [
  ["문서명", TITLE],
  ["프로젝트", SUB],
  ["문서 버전", "1.2"],
  ["작성일", "2026-11-30"],
  ["학번_이름", "202607918_이지호"],
  ["관련 문서", "요구사항 정의서 v1.1, 클래스 다이어그램"],
]);

build(path.join(__dirname, "..", "docs", "시스템_설계서.docx"), [
  section(coverChildren, TITLE, { noFooter: true }),
  section([...s1, ...s2], TITLE),
  section(sLogical, TITLE, { landscape: true, margin: 720 }),
  section(s3, TITLE),
  section(sProc, TITLE, { landscape: true, margin: 720 }),
  section(s4, TITLE),
  section(sPhys, TITLE, { landscape: true, margin: 720 }),
  section(s5, TITLE),
  section(sERD, TITLE, { margin: 720 }),
  section(sFlow, TITLE, { landscape: true, margin: 720 }),
  section(s6, TITLE),
], TITLE);
