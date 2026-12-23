import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { homedir } from "node:os";
const url = process.argv[2] || "http://127.0.0.1:8000/v1";
assert(
  [
    "http://127.0.0.1:8000/v1",
    "http://127.0.0.1:35901",
    "http://127.0.0.1:35892/v1",
    "http://100.126.249.120:8000/v1",
    "http://100.126.249.120:18765/v1",
  ].includes(url),
);
const browser = await chromium.launch({
  channel: "chrome",
  args: [
    "--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream",
  ],
});
try {
  const page = await browser.newPage();
  page.on("pageerror", console.error);
  await page.goto("http://127.0.0.1:8765");
  await page.fill("#url", url);
  await page.fill("#key", "invalid");
  await page.click("#link");
  await page.waitForSelector("#status.err");
  assert.match(await page.innerText("#status"), /API 키/);
  await page.fill(
    "#key",
    readFileSync(
      process.env.RADIANCE_API_KEY_FILE || homedir() + "/.radiance_api_key",
      "utf8",
    ).trim(),
  );
  await page.click("#link");
  await page.waitForSelector("#start:enabled", { timeout: 5000 });
  const modes = (await page.locator("select#mode").count())
    ? ["lamp", "chat"]
    : ["auto"];
  for (const mode of modes) {
    if (mode !== "auto") await page.selectOption("#mode", mode);
    await page.click("#clear");
    await page.click("#start", { timeout: 5000 });
    await page.waitForSelector("#q:enabled, #status.err", { timeout: 240000 });
    assert(await page.isEnabled("#q"), await page.innerText("#status"));
    if (mode === "lamp" || url.includes("18765"))
      assert.match(await page.innerText("#stats"), /영상 토큰/);
    await page.fill("#q", "What is visible? Answer in one short sentence.");
    await page.click("#send");
    await page.waitForSelector("#log p:not(.mine), #status.err", {
      timeout: 120000,
    });
    assert(
      !(await page.locator("#status.err").count()),
      await page.innerText("#status"),
    );
    const answer = await page.locator("#log p:not(.mine)").textContent();
    assert(answer && !answer.startsWith("빈 답변"));
    console.log(answer);
    await page.click("#stop");
    await page.waitForSelector("#link:enabled");
    assert(
      await page.evaluate(
        () => document.querySelector("video").srcObject === null,
      ),
    );
  }
  await page.click("#link");
  assert.equal(await page.inputValue("#key"), "");
} finally {
  await browser.close();
}
