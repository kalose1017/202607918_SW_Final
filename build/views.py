"""4+1 뷰용 다이어그램: 논리 뷰(계층 구조), 프로세스 뷰(시퀀스), 물리 뷰(배치)."""
import os

from common import *  # noqa: F401,F403


# ───────────────────────────── 논리 뷰 ─────────────────────────────
def logical():
    fig, ax = canvas((0, 20.4), (-0.2, 14.4), scale=0.66)

    def chip(x, y, w, h, text, fc=C["white"], ec=C["navy"], size=8.8):
        ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=1.3, zorder=3))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=C["ink"], zorder=4,
                linespacing=1.25)

    def layer(y0, y1, title, fc, ec):
        ax.add_patch(Rectangle((0.5, y0), 15.0, y1 - y0, fc=fc, ec=ec, lw=1.8, zorder=1))
        ax.text(0.75, y1 - 0.3, title, fontsize=10.5, weight="bold", color=ec, va="center", zorder=2)

    def row(y, h, items, w, start=0.75, gap=0.18, **kw):
        for i, t in enumerate(items):
            chip(start + i * (w + gap), y, w, h, t, **kw)

    ax.text(10.2, 14.0, "논리 뷰 — 계층 구조와 컴포넌트", ha="center", fontsize=14, weight="bold", color=C["navy"])

    layer(11.0, 13.4, "① 표현 계층 (React SPA)", C["navy_l"], C["navy"])
    row(11.25, 1.3, ["학생 화면\n과제·제출·결과·피드백", "교수 화면\n대시보드·검토 큐·리포트", "관리자 화면\n사용자·시드 관리",
                     "API 클라이언트\nfetch + 오류 처리", "인증 상태\nJWT 보관·라우트 가드"], 2.7)

    layer(8.2, 10.6, "② API 계층 (FastAPI)", C["navy_l"], C["navy"])
    row(8.45, 1.3, ["auth\nrouter", "assignments\nrouter", "submissions\nrouter", "feedback·review\nrouter",
                    "eval\nrouter", "RBAC·JWT\n의존성(Depends)"], 2.2)

    layer(5.2, 7.6, "③ 응용 서비스 계층", C["teal_l"], C["teal"])
    row(5.45, 1.3, ["Assignment\nService", "Submission\nService", "Grading\nService", "Feedback\nService",
                    "Feedback\nVerifier", "Review\nService", "Evaluation\nService"], 1.93, ec=C["teal"])

    layer(2.5, 4.6, "④ 도메인 계층 (엔티티 + 포트)", C["gray_l"], C["gray"])
    chip(0.75, 2.75, 3.9, 1.3, "엔티티\nUser · Assignment · TestCase\nSubmission · TestResult\nFeedback · Review", ec=C["gray"])
    row(2.75, 1.3, ["«port»\nSubmissionRepository", "«port»\nLanguageRunner", "«port»\nFeedbackGenerator",
                    "«port»\nVerificationRule"], 2.5, start=4.83, ec=C["gray"])

    layer(0.1, 2.0, "⑤ 인프라 계층 (어댑터)", C["amber_l"], C["amber"])
    row(0.3, 1.2, ["SQLite\nRepository", "Docker\nSandbox", "Java·Gcc\nRunner", "Claude\nGenerator",
                   "RuleBased\nGenerator", "Evidence·\nLeakage Rule", "Seed Loader\n(가상 데이터)"], 1.93, ec=C["amber"])

    # 계층 간 호출 화살표
    for ya, yb in [(11.0, 10.6), (8.2, 7.6), (5.2, 4.6)]:
        arrow(ax, (8.0, ya), (8.0, yb), color=C["line"], lw=1.8, ms=16)
    ax.text(8.2, 10.8, "HTTP/JSON 호출", fontsize=8.3, color=C["gray"], va="center")
    ax.text(8.2, 7.9, "서비스 호출", fontsize=8.3, color=C["gray"], va="center")
    ax.text(8.2, 4.9, "포트(인터페이스)에만 의존", fontsize=8.3, color=C["gray"], va="center")
    # 인프라 → 도메인 (구현)
    arrow(ax, (8.0, 2.0), (8.0, 2.5), color=C["amber"], lw=1.8, ls=(0, (5, 3)), style="-|>", ms=16)
    ax.text(8.2, 2.25, "구현(implements) — 의존성 역전", fontsize=8.3, color=C["amber"], va="center")

    # 워커
    ax.add_patch(Rectangle((16.3, 5.2), 3.7, 2.4, fc=C["white"], ec=C["teal"], lw=2.0, zorder=3))
    ax.text(18.15, 7.15, "채점 워커 (별도 프로세스)", ha="center", va="center", fontsize=9.5, weight="bold",
            color=C["teal"], zorder=4)
    ax.text(18.15, 6.15, "큐 폴링 → 채점 →\nAI 피드백 생성·검증\n→ 결과 저장", ha="center", va="center",
            fontsize=8.8, color=C["ink"], zorder=4, linespacing=1.3)
    arrow(ax, (16.3, 6.4), (15.5, 6.4), color=C["teal"], lw=1.8, ms=16)
    ax.text(15.9, 6.75, "호출", fontsize=8, ha="center", color=C["teal"])

    ax.text(16.3, 4.4,
            "의존 규칙\n· 위 계층 → 아래 계층 방향만 허용\n· 서비스는 도메인 포트에만 의존\n· 인프라가 포트를 구현·주입(DI)\n· 점수 산정은 결정론적 채점\n  (LLM은 설명만 담당)",
            fontsize=8.8, color=C["ink"], va="top", linespacing=1.45)
    save(fig, os.path.join(IMG, "logical_view.png"))


# ───────────────────────────── 프로세스 뷰 ─────────────────────────────
def sequence():
    names = ["교수\n(웹)", "학생\n(웹)", "API 서버\n(FastAPI)", "SQLite", "채점 워커", "Docker\n샌드박스", "Claude\nAPI"]
    X = [1.7 + 3.0 * i for i in range(len(names))]
    msgs = [
        ("m", 1, 2, "1. POST /submissions", False),
        ("m", 2, 3, "2. 제출 저장 (QUEUED)", False),
        ("m", 2, 1, "3. 202 (submission_id)", True),
        ("m", 4, 3, "4. 작업 선점 (RUNNING)", False),
        ("m", 4, 5, "5. 컴파일·테스트 실행", False),
        ("m", 5, 4, "6. 실행 결과 반환", True),
        ("m", 4, 3, "7. 결과 저장·점수 산정", False),
        ("m", 4, 6, "8. 피드백 생성 요청 (코드+실제 로그+루브릭)", False),
        ("m", 6, 4, "9. 구조화 JSON 피드백 (근거 인용)", True),
        ("s", 4, 4, "10. 자동 검증 (근거 대조·유출·스키마)", False),
        ("alt", "[검증 통과 & 신뢰도 ≥ 임계치]"),
        ("m", 4, 3, "11. 저장 (VERIFIED·공개)", False),
        ("else", "[검증 경고 또는 신뢰도 낮음]"),
        ("m", 4, 3, "11'. 저장 (NEEDS_REVIEW)", False),
        ("m", 0, 2, "12'. 검토 큐 조회 → 승인·수정·반려", False),
        ("m", 2, 3, "13'. 검토 저장·상태 전이", False),
        ("end",),
        ("m", 1, 2, "14. GET 결과 조회(폴링)", False),
        ("m", 2, 1, "15. 점수·결과·피드백", True),
    ]
    step = 0.78
    H = 3.0 + step * (len(msgs) - 1)
    fig, ax = canvas((0, X[-1] + 1.8), (0, H), scale=0.5)
    ytop = H - 0.5
    ax.text((X[-1] + 1.8) / 2, H - 0.2, "프로세스 뷰 — 제출 · 채점 · AI 피드백 · 검토 시퀀스", ha="center", va="center",
            fontsize=13.5, weight="bold", color=C["navy"])
    ytop = H - 0.9
    for x, n in zip(X, names):
        col = C["teal"] if "Claude" in n else (C["amber"] if "교수" in n else C["navy"])
        ax.add_patch(Rectangle((x - 1.05, ytop - 1.0), 2.1, 1.0, fc=C["white"], ec=col, lw=1.8, zorder=3))
        ax.text(x, ytop - 0.5, n, ha="center", va="center", fontsize=9.5, weight="bold", color=C["ink"], zorder=4,
                linespacing=1.2)
        line(ax, [(x, ytop - 1.0), (x, 0.4)], color=C["gray"], lw=1.0, ls=(0, (4, 4)), z=1)

    y = ytop - 1.0 - step * 0.8
    alt_top = None
    alt_sep = None
    for m in msgs:
        kind = m[0]
        if kind == "m":
            _, a, b, label, dashed = m
            arrow(ax, (X[a], y), (X[b], y), color=C["line"], lw=1.4, ls=(0, (5, 3)) if dashed else "-", ms=13)
            ax.text((X[a] + X[b]) / 2, y + 0.07, label, ha="center", va="bottom", fontsize=8.6, color=C["ink"],
                    zorder=6, bbox=dict(boxstyle="round,pad=0.08", fc="white", ec="none"))
            y -= step
        elif kind == "s":
            _, a, _, label, _ = m
            x = X[a]
            line(ax, [(x, y), (x + 0.9, y), (x + 0.9, y - 0.38)], color=C["line"], lw=1.4)
            arrow(ax, (x + 0.9, y - 0.38), (x, y - 0.38), color=C["line"], lw=1.4, ms=13)
            ax.text(x + 1.05, y - 0.19, label, ha="left", va="center", fontsize=8.6, color=C["ink"], zorder=6, bbox=dict(boxstyle="round,pad=0.08", fc="white", ec="none"))
            y -= step + 0.1
        elif kind == "alt":
            alt_top = y + 0.2
            ax.text(0.55, y - 0.02, "alt", fontsize=8.5, weight="bold", color=C["teal"], va="center")
            ax.text(1.45, y - 0.02, m[1], fontsize=8.5, color=C["teal"], va="center", zorder=6, bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none"))
            y -= step * 0.7
        elif kind == "else":
            alt_sep = y + 0.35
            y += 0.1
            line(ax, [(0.35, alt_sep), (X[4] + 1.3, alt_sep)], color=C["teal"], lw=1.2, ls=(0, (5, 3)))
            ax.text(1.45, y - 0.15, m[1], fontsize=8.5, color=C["teal"], va="center", zorder=6, bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none"))
            y -= step * 0.75
        elif kind == "end":
            alt_bot = y + 0.35
            ax.add_patch(Rectangle((0.35, alt_bot), X[4] + 1.3 - 0.35, alt_top - alt_bot, fill=False, ec=C["teal"],
                                   lw=1.4, zorder=2))
            y -= step * 0.3
    save(fig, os.path.join(IMG, "sequence_view.png"))


# ───────────────────────────── 물리 뷰 ─────────────────────────────
def deployment():
    fig, ax = canvas((0, 20.4), (0, 12.4), scale=0.66)
    ax.text(10.2, 12.0, "물리 뷰 — 배치(Deployment) 구조", ha="center", fontsize=14, weight="bold", color=C["navy"])

    def node(x0, y0, x1, y1, title, ec=C["navy"], fc=C["white"], dashed=False):
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=fc, ec=ec, lw=2.0, zorder=1,
                               ls=(0, (6, 3)) if dashed else "-"))
        ax.text(x0 + 0.2, y1 - 0.3, title, fontsize=10, weight="bold", color=ec, va="center", zorder=2)

    def comp(x0, y0, x1, y1, text, ec=C["navy"], fc=C["navy_l"]):
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=fc, ec=ec, lw=1.5, zorder=3))
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, text, ha="center", va="center", fontsize=9, color=C["ink"], zorder=4,
                linespacing=1.3)

    node(0.4, 3.6, 4.6, 10.6, "«device» 사용자 PC", C["gray"], C["gray_l"])
    comp(0.8, 5.0, 4.2, 9.9, "웹 브라우저\n\nReact SPA\n(Vite 빌드 산출물)\nMonaco 코드 에디터", C["gray"], C["white"])

    node(6.6, 0.6, 16.4, 11.2, "«execution environment» 호스트 PC (Windows 11 / Linux) — Docker Compose",
         C["navy"], "#FAFBFD")
    comp(7.0, 8.6, 10.4, 10.2, "web 컨테이너\nnginx — 정적 파일 서빙 (:8080)")
    comp(7.0, 5.6, 10.4, 7.8, "api 컨테이너\nFastAPI + Uvicorn (:8000)\n인증·REST·검토 API")
    comp(12.6, 5.6, 16.0, 7.8, "worker 컨테이너\nPython 채점 워커\n큐 폴링·AI 피드백·검증", C["teal"], C["teal_l"])
    # 볼륨
    ax.add_patch(Rectangle((9.8, 3.3), 3.3, 1.4, fc=C["amber_l"], ec=C["amber"], lw=1.6, zorder=3))
    ax.text(11.45, 4.0, "data 볼륨\napp.db (SQLite, WAL)", ha="center", va="center", fontsize=9, color=C["ink"], zorder=4,
            linespacing=1.3)
    # Docker Engine + 샌드박스
    node(7.0, 0.9, 16.0, 2.9, "Docker Engine", C["amber"], C["white"])
    for i, x0 in enumerate([7.4, 10.0, 12.6]):
        comp(x0, 1.05, x0 + 2.4, 2.1, "sandbox 컨테이너\n(실행당 1회용)", C["amber"], C["amber_l"])
    ax.text(11.5, 0.3,
            "sandbox: jdk + gcc 이미지 · --network none · --read-only · --memory 256m · --pids-limit 64 · 비루트 · 타임아웃",
            ha="center", fontsize=8.5, color=C["amber"])

    node(17.4, 5.2, 20.1, 8.2, "«external» 외부 서비스", C["teal"], C["teal_l"])
    comp(17.7, 5.5, 19.8, 7.5, "Claude API\n(Anthropic)", C["teal"], C["white"])

    # 연결
    arrow(ax, (4.2, 9.4), (7.0, 9.4), ms=14, style="<->")
    tag(ax, 5.6, 9.75, "HTTP (정적 자원)", size=8.3, color=C["gray"])
    arrow(ax, (4.2, 6.7), (7.0, 6.7), ms=14, style="<->")
    tag(ax, 5.6, 7.05, "REST/JSON (:8000)", size=8.3, color=C["gray"])
    line(ax, [(8.7, 5.6), (8.7, 4.0), (9.8, 4.0)])
    tag(ax, 8.7, 4.95, "파일 I/O", size=8.3, color=C["gray"])
    arrow(ax, (12.9, 5.6), (12.9, 4.7), ms=12)
    tag(ax, 13.9, 5.15, "파일 I/O", size=8.3, color=C["gray"])
    arrow(ax, (15.2, 5.6), (15.2, 2.9), ms=14, color=C["amber"])
    tag(ax, 15.2, 4.2, "docker SDK\n(컨테이너 생성·삭제)", size=8.3, color=C["amber"])
    arrow(ax, (16.0, 6.7), (17.7, 6.7), ms=14, color=C["teal"])
    tag(ax, 16.85, 7.05, "HTTPS", size=8.3, color=C["teal"])
    ax.text(11.5, 6.7, "SQLite 기반 작업 큐\n(status=QUEUED 폴링)", ha="center", va="center", fontsize=8.5,
            color=C["gray"], linespacing=1.3, zorder=5, bbox=dict(boxstyle="round,pad=0.12", fc="#FAFBFD", ec="none"))
    save(fig, os.path.join(IMG, "deployment_view.png"))


if __name__ == "__main__":
    logical()
    sequence()
    deployment()
