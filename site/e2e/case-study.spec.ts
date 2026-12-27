import { expect, test, type Page } from "@playwright/test";

import projectData from "../src/data/project-data.json";
import { findOverlaps } from "./overlaps";

const caseStudyURL = (
  process.env.CASE_STUDY_BASE_URL ??
  "http://127.0.0.1:3000/payments-analytics"
).replace(/\/$/, "");

const expectedSections = [
  "question",
  "contract",
  "model",
  "baseline",
  "validation",
  "ask",
] as const;

// Anchors from the ten-chapter layout that older links may still use.
const legacyAnchors = ["isolation", "classification", "workbench"] as const;

async function openCaseStudy(page: Page) {
  await page.goto(caseStudyURL + "/", {
    waitUntil: "networkidle",
    timeout: 120_000,
  });
  await expect(
    page.getByRole("heading", { name: "The Settlement Gap", level: 1 }),
  ).toBeVisible();
}

async function expectNoPageOverflow(page: Page) {
  const width = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(width.scroll).toBeLessThanOrEqual(width.client + 1);
}

test.describe("authored settlement walkthrough", () => {
  test("keeps the six-chapter investigation readable at the target width", async ({
    page,
  }) => {
    await openCaseStudy(page);

    await expect(page).toHaveTitle(/The Settlement Gap.*workbench that finds them/i);
    await expect(page.locator("h1")).toHaveCount(1);
    for (const sectionId of expectedSections) {
      await expect(page.locator("section#" + sectionId)).toBeAttached();
    }
    for (const anchor of legacyAnchors) {
      await expect(page.locator("#" + anchor)).toBeAttached();
    }

    const navLabels = projectData.navigation.map(({ label }) => label);
    await expect(
      page.getByRole("navigation", { name: "Investigation chapters" }).getByRole("link"),
    ).toHaveText(navLabels);

    await expect(page.getByText(projectData.dataset.version, { exact: true }).first()).toBeVisible();
    await expect(page.getByText(projectData.build.commitSha, { exact: true }).first()).toBeVisible();
    await expect(
      page.getByText(projectData.question.conciseAnswer, { exact: true }).first(),
    ).toBeVisible();
    await expect(page.getByText("Synthetic demo snapshot", { exact: true }).first()).toBeVisible();

    const publicQueryIds = new Set([
      ...projectData.investigationSteps.map(({ queryId }) => queryId),
      projectData.trace.queryId,
      projectData.validation.explainQueryId,
    ]);
    for (const queryId of publicQueryIds) {
      await expect(
        page.locator("code", { hasText: queryId }).filter({ visible: true }).first(),
      ).toBeVisible();
    }

    await expect(page.locator('main img[src*="/media/"]')).toHaveCount(0);
    await expect(page.locator("body")).not.toContainText(/payment-observatory\.vercel\.app/i);
    await expectNoPageOverflow(page);
  });

  test("links one generated payment directly into the workbench", async ({ page }) => {
    await openCaseStudy(page);

    const traceLink = page.getByRole("link", { name: /Trace this payment/i });
    const href = await traceLink.getAttribute("href");
    expect(href).toBeTruthy();
    const target = new URL(href!);
    expect(target.searchParams.get("view")).toBe("trace");
    expect(target.searchParams.get("scenario")).toBe(projectData.trace.scenarioId);
    expect(target.searchParams.get("payment_id")).toBe(projectData.trace.paymentId);

    await expect(page.getByText(projectData.trace.paymentId, { exact: true }).first()).toBeVisible();
    await expect(page.getByText(/session-only/i).first()).toBeVisible();
    await expect(page.getByText(/wake after inactivity/i)).toBeVisible();
  });

  test("replays one real MCP call and publishes the endpoint", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await openCaseStudy(page);

    const ask = page.locator("section#ask");
    await ask.scrollIntoViewIfNeeded();
    await expect(ask.getByRole("heading", { level: 2 })).toHaveText(/Trace it yourself, or ask Claude/);
    await expect(ask.getByText(projectData.ask.question, { exact: true })).toBeVisible();
    await expect(ask.getByText(projectData.ask.answer, { exact: true })).toBeVisible();
    await expect(ask.locator(".mcp-step")).toHaveCount(4);
    for (const step of await ask.locator(".mcp-step").all()) {
      await expect(step).toHaveCSS("opacity", "1");
    }
    // Hosted, the page offers the address. Otherwise it offers a command that works
    // today, and no dead address appears anywhere.
    const connect = ask.locator("#mcp-connect");
    await expect(connect).toHaveText(/^https:\/\/.+\/mcp$|^claude mcp add settlement-gap -- uv /);
    if (!(await connect.textContent())!.startsWith("https://")) {
      expect(await page.content()).not.toContain("onrender.com");
    }
    for (const tool of projectData.ask.tools) {
      await expect(ask.locator("code", { hasText: tool.name }).first()).toBeVisible();
    }
    await expect(ask.getByText(/Refused here/)).toBeVisible();
    await expectNoPageOverflow(page);
  });

  test("preserves keyboard navigation and reduced-motion behaviour", async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop-1440", "One interaction audit is sufficient.");
    await page.emulateMedia({ reducedMotion: "reduce" });
    await openCaseStudy(page);

    await page.keyboard.press("Home");
    await page.keyboard.press("Tab");
    const skipLink = page.getByRole("link", { name: "Skip to the walkthrough" });
    await expect(skipLink).toBeFocused();
    await skipLink.press("Enter");
    await expect(page).toHaveURL(/#main-content$/);

    const scrollBehaviour = await page.evaluate(
      () => getComputedStyle(document.documentElement).scrollBehavior,
    );
    expect(scrollBehaviour).toBe("auto");

    const firstChapter = page
      .getByRole("navigation", { name: "Investigation chapters" })
      .getByRole("link")
      .first();
    await firstChapter.focus();
    await expect(firstChapter).toBeFocused();

    const finalChapter = page
      .getByRole("navigation", { name: "Investigation chapters" })
      .getByRole("link", { name: "Use it" });
    await finalChapter.click();
    await expect(page).toHaveURL(/#ask$/);
    await expect(finalChapter).toHaveAttribute("aria-current", "location");
    const targetTop = await page.locator("section#ask").evaluate(
      (section) => section.getBoundingClientRect().top,
    );
    expect(targetTop).toBeGreaterThanOrEqual(120);
    expect(targetTop).toBeLessThanOrEqual(145);

    await page.goto(caseStudyURL + "/#baseline", { waitUntil: "networkidle" });
    await expect(
      page
        .getByRole("navigation", { name: "Investigation chapters" })
        .getByRole("link", { name: "Investigation" }),
    ).toHaveAttribute("aria-current", "location");
  });

  test("fits a payment by button, keyboard and drag", async ({ page }) => {
    await openCaseStudy(page);
    const fit = page.locator("[data-fit]");
    const tray = fit.locator("[data-fit-case]:not([hidden])");
    const toggle = fit.locator("[data-fit-toggle]");
    const status = fit.locator("[data-fit-status]");

    for (const [index, tally] of projectData.tallies.entries()) {
      await fit.locator("[data-fit-pick]").nth(index).click();
      await expect(tray).toHaveAttribute("data-state", "apart");
      await toggle.focus();
      await page.keyboard.press("Enter");
      await expect(tray).toHaveAttribute("data-state", "fitted");
      await expect(tray.locator(".tally")).toHaveAttribute("data-outcome", tally.outcome);
      await expect(status).toContainText(tally.sentence);
      // The verdict must never sit on top of the wood.
      await expect
        .poll(async () => {
          const settled = await tray.locator(".tally__foil").boundingBox();
          return settled!.y + settled!.height - (await tray.locator(".fit__verdict").boundingBox())!.y;
        })
        .toBeLessThanOrEqual(2);
    }

    await expect(fit.locator("[data-fit-progress]")).toContainText("each broke a different rule");
    await expect(fit.locator("[data-fit-pick]").first()).toContainText("Matched");

    await fit.locator("[data-fit-pick]").first().click();
    const foil = tray.locator(".tally__foil");
    await foil.scrollIntoViewIfNeeded();
    const box = (await foil.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2 - 170, { steps: 6 });
    await page.mouse.up();
    await expect(tray).toHaveAttribute("data-state", "fitted");
  });

  test("moves the counters with the investigation", async ({ page }) => {
    await openCaseStudy(page);
    const steps = page.locator("[data-cloth-step]");
    for (let index = 0; index < (await steps.count()); index += 1) {
      const step = steps.nth(index);
      await step.evaluate((el) => {
        const line = window.innerHeight * (window.innerWidth < 900 ? 0.72 : 0.55);
        window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - line + 40, behavior: "instant" });
      });
      await expect(page.locator("[data-cloth]")).toHaveAttribute(
        "data-step",
        (await step.getAttribute("data-cloth-step"))!,
      );
    }
    await expect(page.locator(".cloth__labels")).toHaveText(`Payment ${projectData.trace.paymentId}`);
  });

  test("shows the day the fix landed", async ({ page }) => {
    await openCaseStudy(page);
    const days = page.locator("[data-days]");
    await days.scrollIntoViewIfNeeded();
    await expect(days.locator("li[data-note]")).toHaveCount(projectData.dayHistory.days.length);
    const first = days.locator("li[data-note]").first();
    await first.hover();
    await expect(days.locator("output")).toHaveText((await first.getAttribute("data-note"))!);
    await expectNoPageOverflow(page);
  });

  test("never stacks text while the wheel turns, down or up", async ({ page }) => {
    test.slow(); // The whole page, twice, in small steps.
    await openCaseStudy(page);
    const { width, height } = page.viewportSize()!;
    await page.mouse.move(width / 2, height / 2);
    const problems: string[] = [];
    for (const direction of [1, -1]) {
      let last = -1;
      for (let turn = 0; turn < 400; turn += 1) {
        await page.mouse.wheel(0, direction * 240);
        await page.waitForTimeout(35);
        const at = await page.evaluate(() => Math.round(window.scrollY));
        for (const pair of await page.evaluate(findOverlaps)) problems.push(`${at}px: ${pair}`);
        if (at === last) break;
        last = at;
      }
    }
    expect([...new Set(problems)]).toEqual([]);
  });

  test("keeps the hero closed once its scroll is over", async ({ page }) => {
    // Laptop and wide-monitor windows, where the words are tight between the halves.
    for (const [width, height] of [[1520, 746], [1366, 620], [1920, 960], [2560, 1300]]) {
      await page.setViewportSize({ width, height });
      await openCaseStudy(page);
      expect(await page.evaluate(findOverlaps), `${width}x${height} at rest`).toEqual([]);
      for (const past of [1, 40, 400]) {
        await page.evaluate((extra) => {
          const hero = document.querySelector<HTMLElement>(".hero")!;
          const stage = document.querySelector<HTMLElement>(".hero__stage")!;
          window.scrollTo({ top: hero.offsetHeight - stage.offsetHeight + extra, behavior: "instant" });
        }, past);
        await expect(page.locator(".hero__copy")).toHaveCSS("opacity", "0");
        await expect(page.locator(".hero__finding")).toHaveCSS("opacity", "1");
        const gap = await page.evaluate(() => {
          const edge = (half: string) => document.querySelector(`.hero .tally__${half}`)!.getBoundingClientRect();
          return Math.abs(edge("foil").top - edge("stock").bottom);
        });
        expect(gap, `${width}x${height}, ${past}px past the end`).toBeLessThan(2);
      }
    }
  });

  test("takes a visitor from the hero straight to a working tray", async ({ page }) => {
    await openCaseStudy(page);
    await page.getByRole("link", { name: "Fit the halves" }).click();
    const nav = page.getByRole("navigation", { name: "Investigation chapters" });
    await expect(nav.getByRole("link", { name: "Contract" })).toHaveAttribute("aria-current", "location");
    const toggle = page.locator("[data-fit-toggle]");
    if (page.viewportSize()!.width > 900) await expect(toggle).toBeInViewport({ ratio: 1 });
    await toggle.click();
    await expect(page.locator("[data-fit-case]:not([hidden])")).toHaveAttribute("data-state", "fitted");

    // The menu names each chapter once it holds the middle of the window.
    for (const { id, label } of projectData.navigation) {
      await page.evaluate((section) => {
        const top = document.getElementById(section)!.getBoundingClientRect().top + window.scrollY;
        window.scrollTo({ top: top - window.innerHeight * 0.4, behavior: "instant" });
      }, id);
      const link = nav.getByRole("link", { name: label, exact: true });
      await expect(link).toHaveAttribute("aria-current", "location");
      if (id !== "question") await expect(link).toBeInViewport({ ratio: 0.9 });
    }
  });

  test("opens a definition when a link points at it, clear of the header", async ({ page }) => {
    await openCaseStudy(page);
    await page.locator(".recommendation a").click();
    const metric = page.locator(`#metric-${projectData.recommendation.successMetricId}`);
    await expect(metric).toHaveAttribute("open", "");
    await expect
      .poll(async () => {
        const nav = (await page.locator(".chapter-nav").boundingBox())!;
        return Math.round((await metric.boundingBox())!.y - (nav.y + nav.height));
      })
      .toBeGreaterThanOrEqual(-1);
    await expect(metric).toBeInViewport();
  });

  test("lands the logo with its gap open", async ({ page }) => {
    await openCaseStudy(page);
    const gap = () =>
      page.locator(".brand .logo").evaluate((logo) => {
        const edge = (half: string) => logo.querySelector(`.logo__${half}`)!.getBoundingClientRect();
        return edge("lower").top - edge("upper").bottom;
      });
    // Six units of a 64 grid at 40px.
    await expect.poll(gap).toBeCloseTo(3.75, 1);
    await page.locator(".brand").hover();
    await expect.poll(gap).toBeLessThan(0.2);
  });

  test("tells the whole story without script", async ({ browser }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop-1440", "One no-script audit is sufficient.");
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto(caseStudyURL + "/");
    for (const tally of projectData.tallies) {
      await expect(page.locator(".fit").getByText(tally.sentence, { exact: true })).toBeVisible();
    }
    for (const step of await page.locator("[data-cloth-step]").all()) {
      await expect(step).toHaveCSS("opacity", "1");
    }
    await expect(page.locator(".versus")).toBeVisible();
    await context.close();
  });

  test("loads only local page assets", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop-1440", "One network audit is sufficient.");
    const externalAssets: string[] = [];
    const caseHost = new URL(caseStudyURL + "/").host;
    page.on("request", (request) => {
      const url = new URL(request.url());
      if (url.protocol.startsWith("http") && url.host !== caseHost) {
        externalAssets.push(request.url());
      }
    });

    await openCaseStudy(page);
    expect(externalAssets).toEqual([]);

    // Static export intentionally ships no React hydration runtime. The two
    // remaining scripts are authored inline behaviour and structured data.
    await expect(page.locator("script[src]")).toHaveCount(0);
    const structuredData = await page
      .locator('script[type="application/ld+json"]')
      .textContent();
    expect(() => JSON.parse(structuredData ?? "")).not.toThrow();
  });
});
