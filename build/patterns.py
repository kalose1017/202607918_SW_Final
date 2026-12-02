"""디자인 패턴 적용 전후 클래스 비교 다이어그램 (디자인 패턴 적용 설명서용)."""
import os

from matplotlib.patches import FancyBboxPatch, Polygon

from common import C, IMG, canvas, line, save

ROW = 0.32  # 멤버 한 줄 높이
HEAD = 0.62  # 클래스 이름 칸 높이


def box(ax, x, y, w, name, members=(), stereo=None, kind="normal"):
    """(x, y)는 왼쪽 위. 상자의 연결점 딕셔너리를 돌려줍니다."""
    fill = {"normal": C["navy_l"], "iface": C["teal_l"], "bad": C["amber_l"], "new": C["white"]}[kind]
    edge = {"normal": C["navy"], "iface": C["teal"], "bad": C["amber"], "new": C["navy"]}[kind]
    two_lines = "\n" in name
    head = HEAD + (0.3 if two_lines else 0) + (0.1 if stereo and two_lines else 0)
    h = head + max(len(members), 0) * ROW + (0.12 if members else 0)
    ax.add_patch(FancyBboxPatch((x, y - h), w, h, boxstyle="square,pad=0", fc=fill, ec=edge, lw=1.4, zorder=3))
    ty = y - head / 2
    if stereo:
        ax.text(x + w / 2, y - 0.17, f"«{stereo}»", ha="center", va="center", fontsize=7.5, color=C["gray"], zorder=4)
        ty = y - 0.17 - (head - 0.17) / 2 - 0.05
    ax.text(x + w / 2, ty, name, ha="center", va="center", fontsize=9.5, fontweight="bold", color=C["ink"], zorder=4,
            fontstyle="italic" if kind == "iface" else "normal")
    if members:
        line(ax, [(x, y - head), (x + w, y - head)], color=edge, lw=1.0, z=4)
        for i, m in enumerate(members):
            ax.text(x + 0.12, y - head - 0.06 - (i + 0.5) * ROW, m, ha="left", va="center", fontsize=8, color=C["ink"], zorder=4)
    return {"top": (x + w / 2, y), "bottom": (x + w / 2, y - h), "left": (x, y - h / 2), "right": (x + w, y - h / 2),
            "x": x, "y": y, "w": w, "h": h}


def _head(ax, p, q, kind):
    """q 끝에 화살촉. kind: open(의존·연관), hollow(실현·상속)."""
    import math
    dx, dy = q[0] - p[0], q[1] - p[1]
    d = math.hypot(dx, dy)
    ux, uy = dx / d, dy / d
    size = 0.22
    bx, by = q[0] - ux * size, q[1] - uy * size
    nx, ny = -uy * size * 0.6, ux * size * 0.6
    if kind == "hollow":
        ax.add_patch(Polygon([q, (bx + nx, by + ny), (bx - nx, by - ny)], closed=True, fc="white", ec=C["line"], lw=1.2, zorder=5))
        return (bx, by)
    line(ax, [(bx + nx, by + ny), q, (bx - nx, by - ny)], lw=1.2, z=5)
    return q


def rel(ax, pts, kind="assoc", label=None, lpos=0.5):
    """kind: assoc(실선 →), dep(점선 →), real(점선 ▷), inh(실선 ▷)."""
    ls = "--" if kind in ("dep", "real") else "-"
    head = "hollow" if kind in ("real", "inh") else "open"
    end = _head(ax, pts[-2], pts[-1], head)
    line(ax, [*pts[:-1], end], ls=ls, lw=1.2)
    if label:
        (x1, y1), (x2, y2) = pts[0], pts[-1]
        ax.text(x1 + (x2 - x1) * lpos, y1 + (y2 - y1) * lpos + 0.22, label, ha="center", va="center", fontsize=7.5,
                color=C["gray"], bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none"), zorder=6)


def realize_up(ax, iface, impls):
    """구현 클래스들(아래)에서 인터페이스(위)로 실현 관계를 그립니다(꺾은선 하나로 모음)."""
    top = iface["bottom"]
    mid_y = max(b["top"][1] for b in impls) + 0.4
    for b in impls:
        line(ax, [b["top"], (b["top"][0], mid_y)], ls="--", lw=1.2)
    xs = [b["top"][0] for b in impls]
    line(ax, [(min(xs + [top[0]]), mid_y), (max(xs + [top[0]]), mid_y)], ls="--", lw=1.2)
    rel(ax, [(top[0], mid_y), top], "real")


def panel(ax, x0, x1, y, title, color):
    ax.text((x0 + x1) / 2, y, title, ha="center", va="center", fontsize=11.5, fontweight="bold", color=color)
    line(ax, [(x0 + 0.2, y - 0.3), (x1 - 0.2, y - 0.3)], color=color, lw=1.0)


def divider(ax, x, y0, y1):
    line(ax, [(x, y0), (x, y1)], color=C["gray"], lw=0.8, ls=":")


def note(ax, x, y, text, color=None):
    ax.text(x, y, text, ha="left", va="top", fontsize=8, color=color or C["gray"], linespacing=1.4)


# ───────── P1. Strategy: 피드백 생성기
def p1():
    fig, ax = canvas((0, 17), (0, 7.6), scale=0.75)
    panel(ax, 0, 6.6, 7.25, "적용 전 (가정한 단순 구현)", C["amber"])
    panel(ax, 6.9, 17, 7.25, "적용 후 (현재 구현)", C["teal"])
    divider(ax, 6.75, 0.2, 7.3)
    fs = box(ax, 0.4, 6.4, 5.8, "FeedbackService", [
        "- provider: str",
        "+ process_next()",
        "- _call_claude(prompt) ← anthropic SDK",
        "- _call_gemini(prompt) ← google-genai SDK",
        "- _rule_based(context)",
        "  if provider == \"claude\": ... elif ...",
    ], kind="bad")
    note(ax, 0.4, fs["y"] - fs["h"] - 0.25,
         "· AI 공급자를 바꾸거나 추가할 때마다\n  FeedbackService를 고쳐야 함(OCP 위반)\n· 외부 SDK에 직접 의존해 테스트에 실제 API 필요\n· 검증·재시도 로직과 호출 코드가 한 클래스에 섞임",
         C["amber"])

    svc = box(ax, 7.3, 6.4, 3.6, "FeedbackService", ["- generator", "- fallback", "+ process_next()"])
    gen = box(ax, 12.1, 6.4, 4.5, "FeedbackGenerator", ["+ generate(context, retry_notes)"], stereo="interface", kind="iface")
    rel(ax, [svc["right"], (gen["left"][0], svc["right"][1])], "assoc", "주·대체 생성기", 0.5)
    y = 3.7
    r = box(ax, 7.3, y, 3.0, "RuleBasedFeedback\nGenerator", [])
    c = box(ax, 10.6, y, 2.9, "ClaudeFeedback\nGenerator", ["- client_factory"])
    g = box(ax, 13.8, y, 2.9, "GeminiFeedback\nGenerator", ["- client_factory"])
    realize_up(ax, gen, [r, c, g])
    cont = box(ax, 7.3, 1.45, 3.6, "Container", ["+ feedback_generators()"], stereo="Composition Root")
    note(ax, 11.3, 1.45, "· 설정(FEEDBACK_GENERATOR)으로 구현체 선택\n· 공급자 추가 = 클래스 1개 추가\n· 테스트는 가짜 클라이언트 주입", C["teal"])
    save(fig, os.path.join(IMG, "pattern_strategy_generator.png"))


# ───────── P2. Strategy: 코드 실행기
def p2():
    fig, ax = canvas((0, 17), (0, 6.4), scale=0.75)
    panel(ax, 0, 6.6, 6.05, "적용 전 (가정한 단순 구현)", C["amber"])
    panel(ax, 6.9, 17, 6.05, "적용 후 (현재 구현)", C["teal"])
    divider(ax, 6.75, 0.2, 6.1)
    gs = box(ax, 0.4, 5.3, 5.8, "GradingService", [
        "+ grade_next()",
        "- _compile_and_run() ← docker SDK",
        "- _judge(outputs)",
        "  (테스트에도 Docker 필요)",
    ], kind="bad")
    note(ax, 0.4, gs["y"] - gs["h"] - 0.25,
         "· 실행 환경(Docker, 가짜, 원격 채점 서버)을\n  바꾸려면 채점 서비스를 고쳐야 함\n· 판정 규칙과 실행 방법이 결합됨", C["amber"])
    svc = box(ax, 7.3, 5.3, 3.6, "GradingService", ["- runner", "+ grade_next()", "judge(), compute_score() 호출"])
    run = box(ax, 12.1, 5.3, 4.5, "CodeRunner", ["+ run(assignment, language, code)", "  → RunResult"], stereo="interface", kind="iface")
    rel(ax, [svc["right"], (run["left"][0], svc["right"][1])], "assoc", "실행 위임", 0.5)
    f = box(ax, 9.0, 2.4, 3.4, "FakeCodeRunner", ["코드 실행 없이 결과 생성"])
    d = box(ax, 13.0, 2.4, 3.6, "DockerSandboxRunner", ["- image, cpus", "제한 걸린 컨테이너 실행"])
    realize_up(ax, run, [f, d])
    note(ax, 7.3, 0.85, "· M3는 Fake, M4에서 Docker로 교체(서비스 코드 수정 없음)\n· 판정(AC/WA…)과 점수 계산은 GradingService에 남음", C["teal"])
    save(fig, os.path.join(IMG, "pattern_strategy_runner.png"))


# ───────── P3. 검증 규칙 파이프라인 (Chain of Responsibility 변형)
def p3():
    fig, ax = canvas((0, 17), (0, 7.0), scale=0.75)
    panel(ax, 0, 6.6, 6.65, "적용 전 (가정한 단순 구현)", C["amber"])
    panel(ax, 6.9, 17, 6.65, "적용 후 (현재 구현)", C["teal"])
    divider(ax, 6.75, 0.2, 6.7)
    vs = box(ax, 0.4, 5.9, 5.8, "FeedbackService", [
        "+ verify(content, context) : bool",
        "   # 1. JSON 형식 검사",
        "   # 2. 오류 유형 대조",
        "   # 3. 근거 인용-원문 대조",
        "   # 4. 정답 유출 검사",
        "   (한 메서드에 모든 규칙)",
    ], kind="bad")
    note(ax, 0.4, vs["y"] - vs["h"] - 0.25,
         "· 규칙 추가·수정 때마다 큰 메서드를 고침\n· 규칙별 단위 테스트와 실패 이유 기록이 어려움\n· 규칙 하나의 예외가 전체 검증을 멈춤", C["amber"])
    svc = box(ax, 7.3, 5.9, 3.0, "FeedbackService", ["- verifier"])
    ver = box(ax, 10.9, 5.9, 2.9, "FeedbackVerifier", ["- rules: list", "+ verify() → Report"])
    rule = box(ax, 14.3, 5.9, 2.4, "VerificationRule", ["+ check() → Result"], stereo="interface", kind="iface")
    rel(ax, [svc["right"], (ver["left"][0], svc["right"][1])], "assoc")
    rel(ax, [ver["right"], (rule["left"][0], ver["right"][1])], "assoc", "1..*", 0.5)
    y = 3.1
    s = box(ax, 7.3, y, 2.2, "SchemaRule", ["형식"])
    dg = box(ax, 9.75, y, 2.3, "DiagnosisRule", ["진단 대조"])
    e = box(ax, 12.3, y, 2.2, "EvidenceRule", ["근거 대조"])
    lk = box(ax, 14.75, y, 2.0, "LeakRule", ["정답 유출"])
    realize_up(ax, rule, [s, dg, e, lk])
    note(ax, 7.3, 1.75, "· 규칙을 순서대로 적용(파이프-필터), 규칙마다 통과 여부·이유를 기록\n· 새 규칙 = 클래스 1개 추가 후 DEFAULT_RULES에 등록\n· 규칙 오류는 '통과 못 함'으로 기록하고 다음 규칙 계속", C["teal"])
    save(fig, os.path.join(IMG, "pattern_verification_rules.png"))


# ───────── P4. Repository + Unit of Work
def p4():
    fig, ax = canvas((0, 17), (0, 7.2), scale=0.75)
    panel(ax, 0, 6.6, 6.85, "적용 전 (가정한 단순 구현)", C["amber"])
    panel(ax, 6.9, 17, 6.85, "적용 후 (현재 구현)", C["teal"])
    divider(ax, 6.75, 0.2, 6.9)
    s1 = box(ax, 0.4, 6.1, 5.8, "SubmissionService", ["- session: sqlalchemy.Session", "+ submit(): session.add(SubmissionModel)", "  session.commit()"], kind="bad")
    s2 = box(ax, 0.4, 4.4, 5.8, "GradingService", ["- session: sqlalchemy.Session", "+ grade_next(): session.execute(update ...)"], kind="bad")
    note(ax, 0.4, s2["y"] - s2["h"] - 0.25,
         "· 서비스가 ORM 모델·SQL에 직접 의존\n· 트랜잭션 경계가 서비스마다 제각각\n· DB 없이 서비스 단위 테스트 불가\n· SQLite → PostgreSQL 교체 시 서비스 전부 수정", C["amber"])
    svc = box(ax, 7.3, 6.1, 3.0, "*Service", ["- uow_factory", "with uow: ... commit()"])
    uow = box(ax, 11.0, 6.1, 2.6, "UnitOfWork", ["+ submissions", "+ assignments …", "+ commit()"], stereo="interface", kind="iface")
    repo = box(ax, 14.2, 6.1, 2.6, "Submission\nRepository", ["+ get(), add()", "+ claim_next_queued()"], stereo="interface", kind="iface")
    rel(ax, [svc["right"], (uow["left"][0], svc["right"][1])], "assoc")
    rel(ax, [uow["right"], (repo["left"][0], uow["right"][1])], "assoc")
    su = box(ax, 10.6, 3.0, 3.4, "SqlAlchemyUnitOfWork", ["- session"])
    sr = box(ax, 14.2, 3.0, 2.6, "SqlSubmission\nRepository", ["mappers로 변환"])
    realize_up(ax, uow, [su])
    realize_up(ax, repo, [sr])
    note(ax, 7.3, 3.0, "infra 계층\n(SQLAlchemy 2,\n SQLite WAL)", C["gray"])
    note(ax, 7.3, 1.55, "· 도메인이 저장소 인터페이스(포트)를 정의하고 인프라가 구현(의존성 역전)\n· 유스케이스 하나 = UnitOfWork 하나 = 트랜잭션 하나, 서비스는 도메인 엔티티만 다룸\n· import-linter로 services → infra 의존을 금지", C["teal"])
    save(fig, os.path.join(IMG, "pattern_repository_uow.png"))


if __name__ == "__main__":
    p1()
    p2()
    p3()
    p4()
