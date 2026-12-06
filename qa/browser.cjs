// Run via smoke.sh against its disposable container. Secrets stay in memory.
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { randomUUID } = require("node:crypto");
const path = require("node:path");
const { chromium } = require("playwright");

const [engine, container, port, output] = process.argv.slice(2);
assert.match(container, /^bsx-standalone-qa-[a-z0-9]+$/);
const origin = "http://127.0.0.1:" + Number(port);
function credential(name) {
  return execFileSync(engine, ["exec", container, "bsx-admin", name], { encoding: "utf8" }).trim();
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_BIN });
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, serviceWorkers: "block" });
    const page = await context.newPage();
    page.setDefaultTimeout(30000);
    await context.route("**/*", route => {
      const req = route.request();
      const url = new URL(req.url());
      if (url.origin === origin && (
        ["GET", "HEAD"].includes(req.method()) ||
        (req.method() === "POST" && ["/login", "/unlock", "/json/heartbeat", "/wallets/recovery-backup"].includes(url.pathname))
      )) return route.continue();
      return route.abort();
    });
    async function inspect(name) {
      const labels = await page.locator("body").innerText();
      assert.ok(!/[\uFFFD\u25A1]|Ã[\u0080-\u00BF]|â[€\u0080-\u009F]/u.test(labels), "Unexpected glyph in " + name);
      if (output) await page.screenshot({ path: path.join(output, name + ".png") });
    }
    async function submit(name) {
      await page.locator("#password").fill(credential(name));
      await page.locator("#auth-btn").click();
    }

    await page.goto(origin + "/wallets");
    await page.waitForURL("**/login");
    await inspect("login");
    await page.locator("#password").fill(randomUUID());
    await page.locator("#auth-btn").click();
    await page.locator("#auth-error").getByText(/Invalid password/i).waitFor();
    await inspect("login-error");
    await submit("web-password");
    await page.waitForURL(url => url.pathname !== "/login");
    const session = (await context.cookies()).find(c => c.name === "basicswap_session_id");
    assert.ok(session && session.httpOnly && session.sameSite === "Lax" && !session.secure);
    await page.goto(origin + "/unlock");
    await page.locator("#auth-btn[name=unlock]").waitFor();
    await inspect("unlock");
    await submit("wallet-password");
    await page.waitForURL(url => url.pathname !== "/unlock", { timeout: 120000 });

    const cdp = await context.newCDPSession(page);
    const sockets = new Map();
    let opened = false;
    await cdp.send("Network.enable");
    cdp.on("Network.webSocketCreated", e => sockets.set(e.requestId, e.url));
    cdp.on("Network.webSocketHandshakeResponseReceived", e => {
      if (sockets.get(e.requestId) === origin.replace("http:", "ws:") + "/ws" && e.response.status === 101) opened = true;
    });
    await page.goto(origin + "/offers");
    await page.locator("#coin_from_button").waitFor();
    await page.locator("#coin_from_button").evaluate(button => button.scrollIntoView({ block: "center", behavior: "instant" }));
    await page.waitForFunction(() => document.querySelector("#coin_from_button").style.width === "210px");
    await page.locator("#coin_from_button").click();
    const bitcoin = page.locator("#coin_from_dropdown label").filter({ hasText: /^\s*Bitcoin\s*$/ });
    await bitcoin.click();
    await page.getByText("Filter Offers (1 selected)", { exact: true }).waitFor();
    await inspect("offers-filter");
    await page.locator("#coin_from_button").click();
    await page.locator("#clearFilters").click();
    assert.match(await page.locator("#coin_from_text").innerText(), /Filter Offers/);
    const header = page.locator('th[data-sortable="true"]').first();
    await header.click();
    const sort = await header.innerText();
    await header.click();
    assert.notEqual(await header.innerText(), sort);
    await inspect("offers-sorted");
    await page.goto(origin + "/wallets");
    await page.getByText("Back up wallets", { exact: true }).click();
    await inspect("wallets-backup");
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download encrypted backup" }).click();
    const file = await download;
    assert.equal(file.suggestedFilename(), "basicswap-wallet-recovery.asc");
    let ciphertext = "";
    for await (const chunk of await file.createReadStream()) ciphertext += chunk;
    assert.match(ciphertext, /^-----BEGIN PGP MESSAGE-----/);
    assert.ok(opened, "The packaged UI did not open its same-origin websocket");
    console.log("PASS rendered login, unlock, filter, clear, sort, recovery download and native /ws upgrade");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
