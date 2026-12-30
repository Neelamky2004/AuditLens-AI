const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const base = "http://127.0.0.1:8765";
async function test() {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(30000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(base);
    await page.locator(".comparison-metrics, .stats").waitFor();
    await page.getByText("USD +18,000", { exact: true }).waitFor();
    const [download] = await Promise.all([
      page.waitForEvent("download"),
      page.getByText("Export report").click(),
    ]);
    assert.equal(download.suggestedFilename(), "AuditLens-review.html");
    assert(
      require("node:fs")
        .readFileSync(await download.path(), "utf8")
        .includes("USD +18,000.00"),
    );
    await page.screenshot({ path: "dashboard.png", fullPage: true });
    await page
      .getByRole("button", { name: "Termination notice", exact: true })
      .click();
    await page.locator("blockquote").nth(1).waitFor();
    assert.match(await page.locator(".answers").innerText(), /90 days/);
    assert((await page.locator(".aiTag").count()) >= 1);
    await page.locator("blockquote .cite").first().click();
    await page.locator("dialog mark").waitFor();
    assert.match(await page.locator("dialog").innerText(), /Page 2 of 2/);
    assert(
      await page
        .getByRole("button", { name: "Next", exact: true })
        .isDisabled(),
    );
    await page.getByRole("button", { name: "Previous", exact: true }).click();
    await page.getByText(/Page 1 of 2/).waitFor();
    await page.getByLabel("Close", { exact: true }).click();
    await page.getByRole("button", { name: "Changed", exact: true }).click();
    assert.equal(await page.locator(".row:not(.heading)").count(), 4);
    for (const width of [390, 768, 1440]) {
      await page.setViewportSize({ width, height: 880 });
      console.log(
        width,
        await page.evaluate(() =>
          Array.from(document.querySelectorAll("*"))
            .filter((x) => x.getBoundingClientRect().right > innerWidth + 1)
            .map((x) => x.tagName + "." + x.className)
            .slice(0, 12),
        ),
      );
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        "overflow " + width,
      );
    }
    await page
      .locator("input[type=file]")
      .setInputFiles("samples/Northstar Agreement v01.pdf");
    await page.getByText(/already in your library/).waitFor();
    assert.deepEqual(errors, []);
    console.log(
      "PASS: report download, Qwen, cited Q&A, highlighted page, comparison, responsive layout, duplicate upload",
    );
  } finally {
    await browser.close();
  }
}
test().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
