"""테스트 케이스·결과표(xlsx) 생성.

입력: build/test_results/의 JUnit XML(백엔드 기본, 실제 샌드박스, 프런트엔드)과 testsheet_cases.py
출력: docs/테스트_케이스_결과표.xlsx

JUnit 파일 만들기(저장소 최상위에서):
  cd backend; .venv\\Scripts\\python -m pytest --junitxml=../build/test_results/backend.xml
  .venv\\Scripts\\python -m pytest -m external --junitxml=../build/test_results/external.xml
  cd ../frontend; npx vitest run --reporter=junit --outputFile=../build/test_results/frontend.xml

실행 결과(PASS/FAIL) 열은 '전체 테스트 결과' 시트를 참조하는 수식이라, 결과 시트만 바꿔도 다시 계산됩니다.
"""

import os
import sys
import xml.etree.ElementTree as ET
from datetime import datetime

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from testsheet_cases import CASES, DEFECTS

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "test_results")
OUT = os.path.normpath(os.path.join(HERE, "..", "docs", "테스트_케이스_결과표.xlsx"))

SUITES = [  # (파일, 구분 이름)
    ("backend.xml", "백엔드(가짜 채점기)"),
    ("external.xml", "실제 Docker 샌드박스"),
    ("frontend.xml", "프런트엔드"),
]

FONT = "맑은 고딕"  # 한글 문서라 맑은 고딕을 씁니다.
NAVY = "1F3A5F"
LIGHT = "E8EEF7"
thin = Side(style="thin", color="B8C2D0")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
HEAD_FONT = Font(name=FONT, bold=True, color="FFFFFF", size=10)
HEAD_FILL = PatternFill("solid", fgColor=NAVY)
BODY_FONT = Font(name=FONT, size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="top", wrap_text=True)

ALL = "'전체 테스트 결과'"


def read_results():
    rows, stamp = [], None
    for file, suite in SUITES:
        root = ET.parse(os.path.join(RESULTS, file)).getroot()
        for ts in root.iter("testsuite"):
            stamp = stamp or ts.get("timestamp")
        for c in root.iter("testcase"):
            cls = c.get("classname", "")
            name = c.get("name", "")
            if file == "frontend.xml":
                module, key = cls, f"{cls}::{name}"
            else:
                module = cls.removeprefix("tests.")
                key = f"{module}::{name}"
            if c.find("failure") is not None or c.find("error") is not None:
                result = "FAIL"
            elif c.find("skipped") is not None:
                result = "SKIP"
            else:
                result = "PASS"
            rows.append((suite, module, key, name, result, round(float(c.get("time", 0)), 3)))
    return rows, stamp


def header(ws, row, titles, widths):
    for i, (t, w) in enumerate(zip(titles, widths), start=1):
        cell = ws.cell(row=row, column=i, value=t)
        cell.font, cell.fill, cell.border = HEAD_FONT, HEAD_FILL, BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[row].height = 30


def body(ws, row, values, center_cols=()):
    for i, v in enumerate(values, start=1):
        cell = ws.cell(row=row, column=i, value=v)
        cell.font, cell.border = BODY_FONT, BORDER
        cell.alignment = CENTER if i in center_cols else WRAP


def title(ws, text, sub):
    ws["A1"] = text
    ws["A1"].font = Font(name=FONT, bold=True, size=15, color=NAVY)
    ws["A2"] = sub
    ws["A2"].font = Font(name=FONT, size=9, color="64748B")


def result_formulas(key_cell, count_cell):
    """자동화 테스트 키로 '전체 테스트 결과'를 찾아 실행 건수와 결과를 계산하는 수식."""
    d, f = f"{ALL}!$D:$D", f"{ALL}!$F:$F"
    count = f'=COUNTIFS({d},{key_cell})+COUNTIFS({d},{key_cell}&"[*")'

    def n(v):
        return f'(COUNTIFS({d},{key_cell},{f},"{v}")+COUNTIFS({d},{key_cell}&"[*",{f},"{v}"))'

    result = f'=IF({count_cell}=0,"미실행",IF({n("FAIL")}>0,"FAIL",IF({n("PASS")}={count_cell},"PASS","SKIP")))'
    return count, result


def color_results(ws, ref):
    green = PatternFill("solid", fgColor="DCFCE7")
    red = PatternFill("solid", fgColor="FEE2E2")
    gray = PatternFill("solid", fgColor="F1F5F9")
    ws.conditional_formatting.add(ref, CellIsRule(operator="equal", formula=['"PASS"'], fill=green))
    ws.conditional_formatting.add(ref, CellIsRule(operator="equal", formula=['"FAIL"'], fill=red))
    ws.conditional_formatting.add(ref, CellIsRule(operator="equal", formula=['"SKIP"'], fill=gray))
    ws.conditional_formatting.add(ref, CellIsRule(operator="equal", formula=['"미실행"'], fill=red))


def main():
    results, stamp = read_results()
    run_at = datetime.fromisoformat(stamp.replace("Z", "+00:00")).strftime("%Y-%m-%d") if stamp else ""
    keys = {r[2] for r in results}
    missing = [c[6] for c in CASES if c[6] not in keys and not any(k.startswith(c[6] + "[") for k in keys)]
    missing += [d[9] for d in DEFECTS if d[9] not in keys and not any(k.startswith(d[9] + "[") for k in keys)]
    if missing:
        sys.exit("결과에 없는 테스트 키:\n" + "\n".join(missing))

    wb = Workbook()
    summary = wb.active
    summary.title = "요약"
    cases_ws = wb.create_sheet("기능별 테스트 케이스")
    defects_ws = wb.create_sheet("결함 및 처리 내역")
    all_ws = wb.create_sheet("전체 테스트 결과")

    # ── 전체 테스트 결과
    title(all_ws, "전체 자동화 테스트 실행 결과", f"JUnit XML에서 읽은 실행 결과입니다. 실행일 {run_at}. 다른 시트의 실행 결과 열이 이 시트를 참조합니다.")
    header(all_ws, 4, ["No", "구분", "모듈(파일)", "테스트 키", "테스트 이름", "결과", "시간(초)"], [6, 20, 34, 60, 60, 8, 9])
    for i, r in enumerate(results, start=1):
        body(all_ws, 4 + i, [i, *r], center_cols=(1, 6, 7))
    last_all = 4 + len(results)
    color_results(all_ws, f"F5:F{last_all}")
    all_ws.freeze_panes = "A5"
    all_ws.auto_filter.ref = f"A4:G{last_all}"

    # ── 기능별 테스트 케이스
    title(cases_ws, "필수 기능별 테스트 케이스", "요구사항(FR·NFR·UC)마다 정상·예외 케이스를 자동화 테스트와 연결했습니다. '실행 결과'는 '전체 테스트 결과' 시트를 참조하는 수식입니다.")
    header(cases_ws, 4, ["TC ID", "요구사항", "기능", "구분", "테스트 시나리오", "입력·사전 조건", "기대 결과", "자동화 테스트(모듈::함수)", "실행 건수", "실행 결과", "실행일"],
           [9, 10, 16, 7, 30, 26, 30, 48, 8, 9, 11])
    for i, (fr, func, kind, scen, given, expect, key) in enumerate(CASES, start=1):
        row = 4 + i
        count, result = result_formulas(f"$H{row}", f"$I{row}")
        body(cases_ws, row, [f"TC-{i:03d}", fr, func, kind, scen, given, expect, key, count, result, run_at], center_cols=(1, 2, 4, 9, 10, 11))
    last_case = 4 + len(CASES)
    color_results(cases_ws, f"J5:J{last_case}")
    cases_ws.freeze_panes = "A5"
    cases_ws.auto_filter.ref = f"A4:K{last_case}"

    # ── 결함 및 처리 내역
    title(defects_ws, "발견 결함 및 처리 내역", "개발·테스트 중 발견한 제품 결함입니다(문서·도구 오류 제외). ID는 AI 활용 로그 및 검증 보고서 3장과 같습니다. '회귀 결과'는 결함 재발을 막는 테스트의 현재 결과입니다.")
    header(defects_ws, 4, ["결함 ID", "발견 일시", "단계", "관련 요구사항", "결함 내용", "원인", "조치", "발견 방법", "상태", "회귀 테스트(모듈::함수)", "실행 건수", "회귀 결과"],
           [9, 11, 12, 12, 34, 30, 32, 14, 8, 46, 8, 9])
    for i, d in enumerate(DEFECTS, start=1):
        row = 4 + i
        count, result = result_formulas(f"$J{row}", f"$K{row}")
        body(defects_ws, row, [*d, count, result], center_cols=(1, 2, 3, 4, 9, 11, 12))
    last_def = 4 + len(DEFECTS)
    color_results(defects_ws, f"L5:L{last_def}")
    defects_ws.freeze_panes = "A5"

    # ── 요약
    title(summary, "테스트 케이스·결과표 요약", "교육기관용 프로그래밍 실습 자동 채점 및 피드백 에이전트 | 202607918_이지호")
    summary.column_dimensions["A"].width = 26
    for col in "BCDEF":
        summary.column_dimensions[col].width = 13
    info = [
        ("실행일", run_at),
        ("실행 환경", "Windows 11, Python 3.13.3, Node.js 22.12.0, Docker 29.10.1"),
        ("실행 명령", "pytest(기본), pytest -m external(실제 Docker 샌드박스), vitest run"),
        ("결과 근거", "build/test_results/*.xml (JUnit XML)"),
    ]
    for i, (k, v) in enumerate(info, start=4):
        summary.cell(row=i, column=1, value=k).font = Font(name=FONT, bold=True, size=10)
        summary.cell(row=i, column=2, value=v).font = BODY_FONT

    r0 = 9
    summary.cell(row=r0 - 1, column=1, value="1. 자동화 테스트 실행 결과").font = Font(name=FONT, bold=True, size=11, color=NAVY)
    header(summary, r0, ["구분", "전체", "PASS", "FAIL", "SKIP", "통과율"], [26, 13, 13, 13, 13, 13])
    for i, (_, suite) in enumerate(SUITES, start=1):
        row = r0 + i
        b, f = f"{ALL}!$B:$B", f"{ALL}!$F:$F"
        body(summary, row, [suite, f"=COUNTIFS({b},$A{row})", f'=COUNTIFS({b},$A{row},{f},"PASS")',
                            f'=COUNTIFS({b},$A{row},{f},"FAIL")', f'=COUNTIFS({b},$A{row},{f},"SKIP")',
                            f"=IF(B{row}=0,0,C{row}/B{row})"], center_cols=(2, 3, 4, 5, 6))
    tot = r0 + len(SUITES) + 1
    body(summary, tot, ["합계", f"=SUM(B{r0 + 1}:B{tot - 1})", f"=SUM(C{r0 + 1}:C{tot - 1})", f"=SUM(D{r0 + 1}:D{tot - 1})",
                        f"=SUM(E{r0 + 1}:E{tot - 1})", f"=IF(B{tot}=0,0,C{tot}/B{tot})"], center_cols=(2, 3, 4, 5, 6))
    for c in range(1, 7):
        summary.cell(row=tot, column=c).font = Font(name=FONT, bold=True, size=10)
        summary.cell(row=tot, column=c).fill = PatternFill("solid", fgColor=LIGHT)
    for row in range(r0 + 1, tot + 1):
        summary.cell(row=row, column=6).number_format = "0.0%"

    r1 = tot + 3
    summary.cell(row=r1 - 1, column=1, value="2. 기능별 테스트 케이스").font = Font(name=FONT, bold=True, size=11, color=NAVY)
    header(summary, r1, ["구분", "케이스 수", "PASS", "FAIL", "SKIP·미실행", "통과율"], [26, 13, 13, 13, 13, 13])
    cw = "'기능별 테스트 케이스'"
    for i, kind in enumerate(["정상", "예외"], start=1):
        row = r1 + i
        k, j = f"{cw}!$D:$D", f"{cw}!$J:$J"
        body(summary, row, [kind, f"=COUNTIFS({k},$A{row})", f'=COUNTIFS({k},$A{row},{j},"PASS")', f'=COUNTIFS({k},$A{row},{j},"FAIL")',
                            f"=B{row}-C{row}-D{row}", f"=IF(B{row}=0,0,C{row}/B{row})"], center_cols=(2, 3, 4, 5, 6))
    tot2 = r1 + 3
    body(summary, tot2, ["합계", f"=SUM(B{r1 + 1}:B{tot2 - 1})", f"=SUM(C{r1 + 1}:C{tot2 - 1})", f"=SUM(D{r1 + 1}:D{tot2 - 1})",
                         f"=SUM(E{r1 + 1}:E{tot2 - 1})", f"=IF(B{tot2}=0,0,C{tot2}/B{tot2})"], center_cols=(2, 3, 4, 5, 6))
    for c in range(1, 7):
        summary.cell(row=tot2, column=c).font = Font(name=FONT, bold=True, size=10)
        summary.cell(row=tot2, column=c).fill = PatternFill("solid", fgColor=LIGHT)
    for row in range(r1 + 1, tot2 + 1):
        summary.cell(row=row, column=6).number_format = "0.0%"
    summary.cell(row=tot2 + 1, column=1, value=f"요구사항 범위: FR-01~FR-27(구현 범위 전체)과 NFR-01·02·11, 핵심 시나리오 S-01~S-04").font = Font(name=FONT, size=9, color="64748B")

    r2 = tot2 + 4
    summary.cell(row=r2 - 1, column=1, value="3. 발견 결함").font = Font(name=FONT, bold=True, size=11, color=NAVY)
    header(summary, r2, ["구분", "건수", "", "", "", ""], [26, 13, 13, 13, 13, 13])
    dw = "'결함 및 처리 내역'"
    body(summary, r2 + 1, ["발견 결함", f"=COUNTA({dw}!$A$5:$A${last_def})"], center_cols=(2,))
    body(summary, r2 + 2, ["해결", f'=COUNTIF({dw}!$I$5:$I${last_def},"해결")'], center_cols=(2,))
    body(summary, r2 + 3, ["회귀 테스트 PASS", f'=COUNTIF({dw}!$L$5:$L${last_def},"PASS")'], center_cols=(2,))
    summary.cell(row=r2 + 5, column=1, value="※ 문서·도구 오류를 포함한 전체 오류 목록은 'AI 활용 로그 및 검증 보고서' 3장에 있습니다.").font = Font(name=FONT, size=9, color="64748B")

    wb.calculation.fullCalcOnLoad = True
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    wb.save(OUT)
    print("saved", OUT, f"(tests={len(results)}, cases={len(CASES)}, defects={len(DEFECTS)})")


if __name__ == "__main__":
    main()
