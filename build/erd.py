"""ERD 생성 (SQLite 스키마 기준)."""
import os

from common import *  # noqa: F401,F403

XL, YL = (0, 22.2), (-6.8, 15.7)
fig, ax = canvas(XL, YL, scale=0.5)
W, HDR, RH = 4.4, 0.55, 0.42

T = {}


def table(name, x, ytop, attrs, color="navy"):
    h = HDR + RH * len(attrs)
    hc = {"navy": C["navy"], "teal": C["teal"], "amber": C["amber"]}[color]
    ax.add_patch(Rectangle((x, ytop - h), W, h, fc="white", ec=hc, lw=1.8, zorder=3))
    ax.add_patch(Rectangle((x, ytop - HDR), W, HDR, fc=hc, ec=hc, lw=1.8, zorder=4))
    ax.text(x + W / 2, ytop - HDR / 2, name, ha="center", va="center", color="white", fontsize=11,
            weight="bold", zorder=5)
    for i, (key, col, typ) in enumerate(attrs):
        y = ytop - HDR - RH * (i + 0.5)
        if i % 2 == 1:
            ax.add_patch(Rectangle((x + 0.02, y - RH / 2), W - 0.04, RH, fc=C["gray_l"], ec="none", zorder=3.5))
        kc = C["red"] if "PK" in key else (C["teal"] if "FK" in key else C["amber"])
        ax.text(x + 0.1, y, key, ha="left", va="center", fontsize=7.5, color=kc, weight="bold", zorder=5)
        ax.text(x + 0.85, y, col, ha="left", va="center", fontsize=9, color=C["ink"], zorder=5,
                weight="bold" if "PK" in key else "normal")
        ax.text(x + W - 0.1, y, typ, ha="right", va="center", fontsize=7.5, color=C["gray"], zorder=5)
    T[name] = (x, ytop, h)


table("users", 0.4, 14.5, [("PK", "id", "INTEGER"), ("UK", "username", "TEXT"), ("", "password_hash", "TEXT"),
                           ("", "name", "TEXT"), ("", "role", "TEXT"), ("", "created_at", "DATETIME")])
table("courses", 6.0, 14.5, [("PK", "id", "INTEGER"), ("UK", "code", "TEXT"), ("", "title", "TEXT"),
                             ("FK", "instructor_id", "INTEGER")])
table("assignments", 11.6, 14.5, [("PK", "id", "INTEGER"), ("FK", "course_id", "INTEGER"), ("", "title", "TEXT"),
                                  ("", "description", "TEXT"), ("", "languages", "TEXT"),
                                  ("", "time_limit_ms", "INTEGER"), ("", "memory_limit_mb", "INTEGER"),
                                  ("", "max_attempts", "INTEGER"), ("", "due_at", "DATETIME"),
                                  ("", "review_mode", "TEXT"), ("", "reference_solution", "TEXT")])
table("test_cases", 17.2, 14.5, [("PK", "id", "INTEGER"), ("FK", "assignment_id", "INTEGER"), ("", "name", "TEXT"),
                                 ("", "input_data", "TEXT"), ("", "expected_output", "TEXT"),
                                 ("", "weight", "INTEGER"), ("", "is_hidden", "BOOLEAN")])
table("enrollments", 3.2, 9.8, [("PK,FK", "course_id", "INTEGER"), ("PK,FK", "user_id", "INTEGER"),
                                ("", "enrolled_at", "DATETIME")])
table("submissions", 11.6, 8.3, [("PK", "id", "INTEGER"), ("FK", "assignment_id", "INTEGER"),
                                 ("FK", "student_id", "INTEGER"), ("", "language", "TEXT"),
                                 ("", "source_code", "TEXT"), ("", "status", "TEXT"), ("", "score", "REAL"),
                                 ("", "attempt_no", "INTEGER"), ("", "submitted_at", "DATETIME"),
                                 ("", "started_at", "DATETIME")])
table("test_results", 17.2, 9.5, [("PK", "id", "INTEGER"), ("FK", "submission_id", "INTEGER"),
                                  ("FK", "test_case_id", "INTEGER"), ("", "verdict", "TEXT"),
                                  ("", "actual_output", "TEXT"), ("", "stderr", "TEXT"),
                                  ("", "time_ms", "INTEGER"), ("", "points", "REAL")])
table("feedbacks", 11.6, 2.5, [("PK", "id", "INTEGER"), ("FK", "submission_id", "INTEGER"),
                               ("", "version", "INTEGER"), ("", "content_json", "TEXT"), ("", "model", "TEXT"),
                               ("", "confidence", "REAL"), ("", "verification_json", "TEXT"),
                               ("", "status", "TEXT"), ("", "published_at", "DATETIME")], "teal")
table("reviews", 6.0, 2.8, [("PK", "id", "INTEGER"), ("FK", "feedback_id", "INTEGER"),
                            ("FK", "reviewer_id", "INTEGER"), ("", "decision", "TEXT"),
                            ("", "edited_content", "TEXT"), ("", "comment", "TEXT"),
                            ("", "reviewed_at", "DATETIME")], "amber")
table("eval_cases", 17.2, 5.0, [("PK", "id", "INTEGER"), ("FK", "submission_id", "INTEGER"),
                                ("", "expected_error_type", "TEXT"), ("", "expected_root_cause", "TEXT"),
                                ("", "expected_evidence", "TEXT")], "teal")
table("eval_results", 17.2, -0.3, [("PK", "id", "INTEGER"), ("FK", "run_id", "INTEGER"),
                                   ("FK", "case_id", "INTEGER"), ("", "diagnosis_correct", "BOOLEAN"),
                                   ("", "citation_valid", "BOOLEAN"), ("", "leaked", "BOOLEAN")], "teal")
table("eval_runs", 11.6, -2.3, [("PK", "id", "INTEGER"), ("", "started_at", "DATETIME"), ("", "model", "TEXT"),
                                ("", "prompt_version", "TEXT"), ("", "diagnosis_accuracy", "REAL"),
                                ("", "citation_accuracy", "REAL"), ("", "leak_rate", "REAL")], "teal")


def conn(pts, one_label="1", many_label="N", note=None):
    line(ax, pts, color=C["line"], lw=1.4, z=2)
    for (p, q, lab) in ((pts[0], pts[1], one_label), (pts[-1], pts[-2], many_label)):
        dx, dy = q[0] - p[0], q[1] - p[1]
        n = (dx * dx + dy * dy) ** 0.5
        ux, uy = dx / n, dy / n
        # 선분 방향으로 0.3, 수직으로 0.22 이동한 곳에 라벨
        ax.text(p[0] + ux * 0.32 - uy * 0.2, p[1] + uy * 0.32 + ux * 0.2, lab, fontsize=9.5, weight="bold",
                color=C["navy"], ha="center", va="center", zorder=6)
    if note:
        mx = (pts[0][0] + pts[-1][0]) / 2
        my = (pts[0][1] + pts[-1][1]) / 2
        tag(ax, note[0], note[1], note[2], size=7.5, color=C["gray"])


Y = 13.74
conn([(4.8, Y), (6.0, Y)])                                  # users 1:N courses (강사)
conn([(10.4, Y), (11.6, Y)])                                # courses 1:N assignments
conn([(16.0, Y), (17.2, Y)])                                # assignments 1:N test_cases
conn([(2.1, 11.43), (2.1, 8.9), (3.2, 8.9)])                # users 1:N enrollments
conn([(7.0, 12.27), (7.0, 9.8)])                            # courses 1:N enrollments
conn([(13.8, 9.33), (13.8, 8.3)])                           # assignments 1:N submissions
conn([(1.5, 11.43), (1.5, 4.6), (11.6, 4.6)])               # users 1:N submissions (학생)
conn([(0.9, 11.43), (0.9, 1.0), (6.0, 1.0)])                # users 1:N reviews (검토자)
conn([(13.8, 3.55), (13.8, 2.5)])                           # submissions 1:N feedbacks
conn([(11.6, 1.5), (10.4, 1.5)])                            # feedbacks 1:N reviews
conn([(16.0, 6.5), (17.2, 6.5)])                            # submissions 1:N test_results
conn([(19.4, 11.01), (19.4, 9.5)])                          # test_cases 1:N test_results
conn([(16.0, 4.4), (17.2, 4.4)], one_label="1", many_label="0..1")  # submissions 1:0..1 eval_cases
conn([(19.4, 2.35), (19.4, -0.3)])                          # eval_cases 1:N eval_results
conn([(16.0, -2.9), (17.2, -2.9)])                          # eval_runs 1:N eval_results

# 관계 이름 라벨
for x, y, s in [(5.4, 14.2, "지도"), (11.0, 14.2, "포함"), (16.6, 14.2, "검증"),
                (14.3, 8.8, "제출"), (14.75, 3.02, "AI 피드백"), (10.9, 2.0, "검토"),
                (19.9, 10.25, "결과"), (16.6, 6.95, "채점"), (16.6, 4.85, "평가용")]:
    ax.text(x, y, s, ha="center", va="center", fontsize=8, color=C["gray"], style="italic", zorder=6)
ax.text(1.9, 6.0, "학생(제출)", fontsize=8, color=C["gray"], style="italic", rotation=90, va="center", ha="center")
ax.text(0.45, 6.0, "검토자", fontsize=8, color=C["gray"], style="italic", rotation=90, va="center", ha="center")
ax.text(1.2, 9.4, "수강", fontsize=8, color=C["gray"], style="italic", ha="center", va="center")

# 범례
ax.add_patch(Rectangle((0.4, -6.4), 10.2, 4.4, fc="white", ec=C["gray"], lw=1.0))
ax.text(0.6, -2.35, "범례 및 설계 규칙", fontsize=10, weight="bold", color=C["navy"], va="center")
legend = [
    ("PK", C["red"], "기본키"),
    ("FK", C["teal"], "외래키"),
    ("UK", C["amber"], "유일키"),
]
for i, (k, c, t) in enumerate(legend):
    ax.text(0.7, -2.9 - i * 0.42, k, fontsize=8.5, weight="bold", color=c, va="center")
    ax.text(1.3, -2.9 - i * 0.42, t, fontsize=9, color=C["ink"], va="center")
ax.text(0.6, -4.4,
        "1 ─ N : 일대다,  1 ─ 0..1 : 일대영/일\n"
        "녹색 헤더: AI 피드백·정확도 측정 영역\n"
        "주황 헤더: 사람 확인(교수 검토) 영역\n"
        "SQLite: PRAGMA foreign_keys=ON, WAL 모드\n"
        "status/role/verdict/decision은 CHECK 제약",
        fontsize=8.3, color=C["ink"], va="top", linespacing=1.55)

ax.text(11.2, 15.3, "ERD — AI 기반 프로그래밍 실습 자동 채점·피드백 시스템 (SQLite)", ha="center", va="center",
        fontsize=14, weight="bold", color=C["navy"])

save(fig, os.path.join(IMG, "erd.png"))
