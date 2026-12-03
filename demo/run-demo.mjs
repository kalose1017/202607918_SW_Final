// 3분 시연 영상용 자동 시연 스크립트 (시연_시나리오.md의 타임라인을 그대로 재생합니다)
//
// 실행:   cd demo; npm.cmd install; node run-demo.mjs
// 옵션:   --student student05   제출·검토에 쓸 학생 계정 (기본 student04)
//         --review student03    교수 검토에서 열 학생(기본: 제출한 학생, 큐에 없으면 첫 항목)
//         --dry                 제출·승인 버튼을 누르지 않고 화면 이동만 확인(데이터 변경 없음)
//         --fast                대기 시간을 줄여 빠르게 확인
//         --headless            창을 띄우지 않고 실행(동작 확인용)
//
// 계정은 시드(backend/seed)의 가상 계정입니다. 실제 개인정보가 아닙니다.

import { chromium } from "playwright-core";

const args = process.argv.slice(2);
const opt = (name, fallback) => {
  const i = args.indexOf(name);
  return i >= 0 && args[i + 1] ? args[i + 1] : fallback;
};
const DRY = args.includes("--dry");
const FAST = args.includes("--fast");
const HEADLESS = args.includes("--headless");
const STUDENT = opt("--student", "student04");
const REVIEW_STUDENT = opt("--review", STUDENT); // 검토할 학생(없으면 큐의 첫 항목)
const PROFESSOR = "prof01";
const PASSWORD = "password1234"; // 시드 가상 계정 공통 비밀번호
const BASE = opt("--url", "http://localhost:8080");

const WRONG = `import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        long a = sc.nextLong();
        long b = sc.nextLong();
        System.out.println(a - b);
    }
}
`;
const FIXED = WRONG.replace("a - b", "a + b");

// ───────── 연출 도우미

const pause = (sec) => new Promise((r) => setTimeout(r, (FAST ? 0.15 : 1) * sec * 1000));
const t0 = Date.now();
const log = (msg) => {
  const s = Math.round((Date.now() - t0) / 1000);
  console.log(`[${String(Math.floor(s / 60))}:${String(s % 60).padStart(2, "0")}] ${msg}`);
};

// 화면 녹화에 마우스 위치가 보이도록 가짜 커서를 그립니다(실제 마우스 이동을 따라감).
const CURSOR = `
(() => {
  const draw = () => {
    if (document.getElementById("__demo_cursor")) return;
    const c = document.createElement("div");
    c.id = "__demo_cursor";
    c.style.cssText = "position:fixed;left:-50px;top:-50px;width:22px;height:22px;margin:-11px 0 0 -11px;" +
      "border-radius:50%;background:rgba(239,68,68,.35);border:2px solid rgba(239,68,68,.9);" +
      "pointer-events:none;z-index:2147483647;transition:transform .15s";
    document.body.appendChild(c);
    addEventListener("mousemove", (e) => { c.style.left = e.clientX + "px"; c.style.top = e.clientY + "px"; }, true);
    addEventListener("mousedown", () => { c.style.transform = "scale(.7)"; }, true);
    addEventListener("mouseup", () => { c.style.transform = "scale(1)"; }, true);
  };
  if (document.body) draw(); else addEventListener("DOMContentLoaded", draw);
})();`;

let mouse = { x: 640, y: 400 };

async function moveTo(page, locator) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (!box) return;
  const x = box.x + box.width / 2;
  const y = box.y + box.height / 2;
  await page.mouse.move(x, y, { steps: FAST ? 2 : 18 });
  mouse = { x, y };
}

async function click(page, locator) {
  await moveTo(page, locator);
  await pause(0.3);
  await locator.click();
}

async function typeInto(page, locator, text, delay = 18) {
  await click(page, locator);
  await locator.pressSequentially(text, { delay: FAST ? 0 : delay });
}

async function smoothScroll(page, dy, sec = 1.5) {
  const steps = FAST ? 2 : 20;
  for (let i = 0; i < steps; i++) {
    await page.mouse.wheel(0, dy / steps);
    await pause(sec / steps);
  }
}

async function login(page, user) {
  await page.goto(`${BASE}/login`);
  await pause(1);
  await typeInto(page, page.getByLabel("아이디"), user, 70);
  await typeInto(page, page.getByLabel("비밀번호"), PASSWORD, 40);
  await pause(0.5);
  await click(page, page.getByRole("button", { name: "로그인" }));
  await page.waitForURL(/\/assignments/);
}

async function logout(page) {
  await click(page, page.getByRole("button", { name: "로그아웃" }));
  await page.waitForURL(/\/login/);
}

async function submitCode(page, code) {
  await click(page, page.getByRole("link", { name: "두 수의 합" }).first());
  await page.waitForURL(/\/assignments\/\d+/);
  await pause(2.5); // 과제 설명·공개 테스트를 보여 줌
  const editor = page.getByPlaceholder("public class Main { ... }");
  await editor.scrollIntoViewIfNeeded();
  await pause(1);
  await typeInto(page, editor, code, 12);
  await pause(1.5);
  const submit = page.getByRole("button", { name: "제출", exact: true });
  if (DRY) {
    await moveTo(page, submit);
    log("(--dry) 제출 버튼은 누르지 않음");
    return false;
  }
  await click(page, submit);
  await page.waitForURL(/\/submissions\/\d+/);
  return true;
}

// ───────── 시나리오

async function main() {
  const browser = await chromium.launch({
    channel: "chrome", // 설치된 Google Chrome 사용
    headless: HEADLESS,
    ignoreDefaultArgs: ["--enable-automation"], // "자동화 소프트웨어가 제어 중" 안내줄 숨김
    args: ["--start-maximized", "--disable-infobars"],
  });
  const context = await browser.newContext({ viewport: HEADLESS ? { width: 1366, height: 820 } : null });
  await context.addInitScript(CURSOR);
  const page = await context.newPage();
  page.setDefaultTimeout(20_000);

  // 0:00 소개 — 로그인 화면
  log("소개: 로그인 화면");
  await page.goto(`${BASE}/login`);
  await pause(10);

  // 0:10 학생 로그인, 틀린 코드 제출
  log(`학생(${STUDENT}) 로그인`);
  await login(page, STUDENT);
  await pause(2);
  log("틀린 코드(a - b) 제출");
  const submitted = await submitCode(page, WRONG);

  if (submitted) {
    // 채점 결과(자동 새로 고침) → AI 피드백
    log("채점 대기");
    await page.getByText("채점 완료").first().waitFor({ timeout: 90_000 });
    log("채점 완료: 테스트별 결과");
    await pause(4);
    await smoothScroll(page, 450, 2);
    await pause(4); // 공개 테스트는 출력까지, 히든은 판정만
    log("AI 피드백 대기");
    const hint = page.getByRole("button", { name: /다음 힌트 보기/ });
    try {
      await hint.waitFor({ timeout: 90_000 });
      await hint.scrollIntoViewIfNeeded();
      await smoothScroll(page, -150, 0.8);
      log("AI 피드백: 검증 배지, 원인, 근거");
      await pause(7);
      await click(page, hint);
      log("힌트 2단계");
      await pause(4);
      await click(page, hint);
      log("힌트 3단계");
      await pause(5);
    } catch {
      log("AI 피드백이 90초 안에 오지 않아 다음 장면으로 넘어갑니다");
    }

    // 고친 코드 재제출 → 100점
    log("고친 코드(a + b) 재제출");
    await page.goto(`${BASE}/assignments`);
    await pause(1);
    await submitCode(page, FIXED);
    await page.getByText("채점 완료").first().waitFor({ timeout: 90_000 });
    log("100점");
    await pause(4);
    await smoothScroll(page, 400, 1.5);
    await pause(3);
  } else {
    await pause(2);
  }

  // 교수: 검토 → 승인
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
  await pause(1);
  await logout(page);
  log(`교수(${PROFESSOR}) 로그인`);
  await login(page, PROFESSOR);
  await pause(1);
  await click(page, page.getByRole("link", { name: "피드백 검토" }));
  await page.getByRole("heading", { name: "AI 피드백 검토" }).waitFor();
  log("검토 큐");
  await pause(4);
  // 제출한 학생의 검토 항목이 있으면 그것을, 없으면 큐의 첫 항목을 엽니다.
  const reviewLinks = page.getByRole("row").getByRole("link", { name: "검토" });
  await reviewLinks.first().waitFor();
  const mine = page.getByRole("row").filter({ hasText: `${REVIEW_STUDENT} (` });
  const target = (await mine.count()) > 0 ? mine.first().getByRole("link", { name: "검토" }) : reviewLinks.first();
  await click(page, target);
  await page.waitForURL(/\/reviews\/\d+/);
  log("검토 상세: 코드·테스트 결과");
  await pause(3);
  await smoothScroll(page, 700, 2.5);
  log("검토 상세: 검증 항목 4개·피드백");
  await pause(5);
  await smoothScroll(page, 600, 2);
  await pause(3);
  const comment = page.getByRole("textbox").last();
  await typeInto(page, comment, "근거 확인함", 90);
  await pause(1.5);
  const approve = page.getByRole("button", { name: "승인", exact: true });
  if (DRY) {
    await moveTo(page, approve);
    log("(--dry) 승인 버튼은 누르지 않음");
    await pause(2);
  } else {
    await click(page, approve);
    await page.waitForURL(/\/reviews$/);
    log("승인 완료 → 큐에서 사라짐");
    await pause(3);
  }

  // 대시보드
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
  await pause(0.8);
  await click(page, page.getByRole("link", { name: "대시보드" }));
  await page.getByRole("heading", { name: "대시보드" }).waitFor();
  log("대시보드");
  await pause(5);
  await smoothScroll(page, 500, 2);
  await pause(4);
  const csv = page.getByRole("button", { name: "성적 CSV 내려받기" });
  await moveTo(page, csv); // 가리키기만 함(내려받지 않음)
  log("성적 CSV 버튼");
  await pause(3);

  // AI 정확도
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
  await pause(0.8);
  await click(page, page.getByRole("link", { name: "AI 정확도" }));
  await page.getByRole("heading", { name: "AI 정확도 리포트" }).waitFor();
  log("AI 정확도 리포트");
  await pause(9);
  await smoothScroll(page, 350, 1.5);
  log("측정 이력·오류 유형별 결과");
  await pause(7);
  await smoothScroll(page, -350, 1.5);
  await pause(4);
  log("끝 — 녹화를 멈춘 뒤 Enter를 누르면 창이 닫힙니다");

  if (!HEADLESS) {
    await new Promise((r) => process.stdin.once("data", r));
  }
  await browser.close();
}

main().catch((err) => {
  console.error("시연 중 오류:", err.message);
  console.error("Docker 실행 여부(docker compose ps)와 학생 계정의 남은 제출 횟수를 확인하세요.");
  process.exit(1);
});
