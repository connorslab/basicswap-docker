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
        (req.method() === "POST" && ["/login", "/unlock", "/docker/wallets", "/json/heartbeat", "/wallets/recovery-backup"].includes(url.pathname))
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
    function locked() {
      const info = execFileSync(engine, ["exec", container, "/opt/coins/particl/particl-cli",
        "-datadir=/data/orderbook/data/particl", "getwalletinfo"], { encoding: "utf8" });
      return !JSON.parse(info).unlocked_until;
    }
    assert.ok(locked(), "An invalid password unlocked the wallet");
    const apiLogin = await context.request.post(origin + "/login", {
      headers: { Origin: origin }, data: { password: credential("web-password") },
    });
    assert.equal(apiLogin.status(), 200);
    assert.ok(locked(), "An API login unlocked the wallet");
    await context.clearCookies();
    await submit("web-password");
    await page.waitForURL(url => url.pathname !== "/login");
    const session = (await context.cookies()).find(c => c.name === "basicswap_session_id");
    assert.ok(session && session.httpOnly && session.sameSite === "Lax" && !session.secure);
    await page.goto(origin + "/wallets");
    await page.getByText("Back up wallets", { exact: true }).waitFor();
    // A pending wallet must keep its place, including between two loaded cards.
    const cards = page.locator("[data-wallet]");
    const expectedWallets = ["BTC", "LTC", "XMR", "PIVX", "DASH", "FIRO", "BCH", "DOGE", "ETH", "USDC_ARC", "BTCB2"];
    const checkGrid = async () => {
      const grid = await cards.evaluateAll(nodes => nodes.map(node => ({
        ticker: node.dataset.wallet,
        sameParent: node.parentElement === nodes[0].parentElement,
        width: Math.round(node.getBoundingClientRect().width),
        link: node.querySelector("a")?.getAttribute("href"),
      })));
      assert.equal(grid[0]?.ticker, "BTCB2", "XBT must be first before and after its scan");
      assert.deepEqual(grid.map(item => item.ticker).sort(), [...expectedWallets].sort());
      for (const item of grid) {
        assert.ok(item.sameParent && item.width > 0 && item.width === grid[0].width, item.ticker);
        assert.equal(item.link, "/wallet/" + item.ticker);
      }
    };
    await checkGrid();
    await inspect("wallets-grid");
    await page.setViewportSize({ width: 390, height: 844 });
    await checkGrid();
    await inspect("wallets-mobile");
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto(origin + "/settings");
    await page.locator("#coins-tab").waitFor();
    assert.equal(await page.locator('.coin-card[data-coin="stable"]').count(), 0);
    assert.equal(await page.locator('.coin-card[data-coin="bitcoinblake2b"]').count(), 1);
    for (const coin of ["bitcoincash", "dogecoin", "dash", "firo", "pivx"]) {
      assert.equal(await page.locator(`.coin-card[data-coin="${coin}"]`).count(), 1, coin);
    }
    await page.getByRole("link", { name: "Wallet connections" }).click();
    for (const ticker of ["btc", "xbt"]) {
      const select = page.locator('select[name="' + ticker + '"]');
      assert.equal(await select.inputValue(), "public");
      assert.equal(await select.locator("option").count(), 6);
      await select.selectOption("electrs-pruned");
    }
    await page.locator("input[name=password]").fill(credential("web-password"));
    await page.getByRole("button", { name: "Verify and save connections" }).click();
    await page.getByRole("status").filter({ hasText: /Each local index/ }).waitFor();
    await inspect("wallet-connections-error");
    await page.locator("input[name=password]").fill(credential("web-password"));
    await page.getByRole("button", { name: "Verify and save connections" }).click();
    await page.getByRole("status").filter({ hasText: /Connections saved/ }).waitFor();
    await inspect("wallet-connections-saved");

    assert.equal(locked(), false, "Interactive service sign-in did not unlock wallets");
    // Exercise the read-only Compose override inside this disposable container.
    const mount = "/data/electrum.json";
    execFileSync(engine, ["exec", "--user", "0", container, "python", "-c",
      "from pathlib import Path; Path('/data/electrum.json').write_text('{\"btc\":\"fulcrum\",\"xbt\":\"electrs-pruned\"}')"]);
    try {
      await page.goto(origin + "/docker/wallets");
      assert.ok(await page.locator('select[name="btc"]').isDisabled());
      assert.equal(await page.locator('select[name="xbt"]').inputValue(), "electrs-pruned");
      assert.equal(await page.locator("button").count(), 0);
      const resp = await context.request.post(origin + "/docker/wallets", {
        headers: { Origin: origin }, form: { btc: "public", xbt: "public", password: credential("web-password") },
      });
      assert.equal(resp.status(), 409);
      await inspect("wallet-connections-mounted");
    } finally {
      execFileSync(engine, ["exec", "--user", "0", container, "rm", mount]);
    }
    const cdp = await context.newCDPSession(page);
    const sockets = new Map();
    let opened = false;
    await cdp.send("Network.enable");
    cdp.on("Network.webSocketCreated", e => sockets.set(e.requestId, e.url));
    cdp.on("Network.webSocketHandshakeResponseReceived", e => {
      if (sockets.get(e.requestId) === origin.replace("http:", "ws:") + "/ws" && e.response.status === 101) opened = true;
    });
    // A slow XBT provider can leave the first price snapshot incomplete.
    const priceReads = [];
    await page.route(origin + "/json/coinprices", route => {
      priceReads.push(route.request().postDataJSON().refresh);
      const rates = { BTC: 50000, LTC: 40, ETH: 1500, XMR: 350, USDC_ARC: 1 };
      if (priceReads.length > 1) rates.BTCB2 = 162.5;
      return route.fulfill({ json: { currency: "USD", source: "oracle", rates } });
    });
    await page.route(origin + "/json/coinhistory", route => route.fulfill({ json: {
      data: { BTCB2: [[Date.now() - 84300000, 125], [Date.now(), 162.5]], BTC: [] }
    } }));
    await page.route(origin + "/json/coinvolume", route => route.fulfill({ json: { data: { LTC: { volume_24h: 100 } } } }));
    await page.goto(origin + "/offers");
    const card = page.locator("#btcb2-container");
    await card.locator("#btcb2-price-usd").filter({hasText: "N/A"}).waitFor({timeout: 10000});
    assert.match(await page.locator("#ltc-price-usd").innerText(), /40/);
    if (output) await card.screenshot({ path: path.join(output, "price-missing.png") });
    await card.locator("#btcb2-price-usd").filter({ hasText: "162.5" }).waitFor();
    assert.match(await card.innerText(), /0\.00325000/);
    assert.match(await card.innerText(), /30\.00%/);
    assert.deepEqual(priceReads, [false, false], "Only retry the local quote lookup");
    if (output) await card.screenshot({ path: path.join(output, "price-recovered.png") });
    console.log("PASS delayed XBT price, BTC conversion and 24h change");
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
    // Exercise both rate directions even when the live order book is empty.
    const rates = await page.evaluate(() => {
      const table = document.createElement("table");
      table.id = "qa-rates";
      table.className = "bg-white dark:bg-gray-800";
      table.style.cssText = "position:fixed;top:10px;left:10px;z-index:99999";
      for (const [from, to] of [["Bitcoin Blake2b", "Bitcoin"], ["Monero", "XBT"], ["BTCB2", "USDC (Arc)"], ["Bitcoin", "Litecoin"]]) {
        const row = table.insertRow();
        row.innerHTML = createRateColumn({ offer_id: "fixture", rate: "0.5" }, from, to);
      }
      document.body.append(table);
      return Array.from(table.rows, row => row.innerText);
    });
    for (const [i, pair] of ["BTC/XBT", "XBT/XMR", "USDC_ARC/XBT", "LTC/BTC"].entries()) {
      assert.ok(rates[i].includes("0.50000000 " + pair), rates[i]);
      assert.ok(rates[i].includes("2.00000000 " + pair.split("/").reverse().join("/")), rates[i]);
    }
    assert.equal(await page.evaluate(() => getCoinSymbol("Bitcoin Blake2b")), "BTCB2");
    if (output) await page.locator("#qa-rates").screenshot({ path: path.join(output, "rates.png") });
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
