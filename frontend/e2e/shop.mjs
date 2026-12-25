import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtemp, readFile, rm, realpath } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { once } from "node:events";

const origin = process.env.SHOP_URL || "http://localhost:5173";
const username = process.env.SHOP_TEST_USER;
const password = process.env.SHOP_TEST_PASSWORD;
const chrome = process.env.CHROME_PATH
  || join(process.env.ProgramFiles || "/usr/bin", process.platform === "win32" ? "Google/Chrome/Application/chrome.exe" : "google-chrome");
const catalogOnly = process.argv.includes("--catalog-only");
if (!catalogOnly) assert(username && password, "Set SHOP_TEST_USER and SHOP_TEST_PASSWORD to a local customer account");
const catalog = await (await fetch(`${origin}/api/shop/catalog?category=Laptop&size=50`)).json();
const item = catalogOnly
  ? catalog.items.find(product => product.source_name && !product.can_order)
  : catalog.items.find(product => product.can_order && product.sale_price <= 20_000_000)
    ?? catalog.items.find(product => product.can_order);
assert(item, catalogOnly ? "An imported reference laptop is required" : "A stocked laptop is required for the E2E checkout");

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function until(check, label) {
  for (let attempt = 0; attempt < 80; attempt++) {
    const result = await check();
    if (result) return result;
    await sleep(200);
  }
  throw new Error(`Timed out: ${label}`);
}

const temp = await realpath(tmpdir());
const profile = await mkdtemp(join(temp, "technova-e2e-"));
const browser = spawn(chrome, ["--headless", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank"], { windowsHide: true });
let launchError;
browser.on("error", error => { launchError = error; });
let socket;
try {
  const port = await until(async () => {
    if (launchError) throw launchError;
    return (await readFile(join(profile, "DevToolsActivePort"), "utf8").catch(() => "")).split("\n")[0];
  }, "Chrome");
  const pages = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  socket = new WebSocket(pages.find(page => page.type === "page").webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
  let id = 0;
  const calls = new Map();
  socket.onmessage = ({ data }) => {
    const reply = JSON.parse(data);
    if (!calls.has(reply.id)) return;
    const { resolve, reject } = calls.get(reply.id);
    calls.delete(reply.id);
    if (reply.error) reject(new Error(reply.error.message)); else resolve(reply.result);
  };
  function cdp(method, params) {
    return new Promise((resolve, reject) => {
      calls.set(++id, { resolve, reject });
      socket.send(JSON.stringify({ id, method, params }));
    });
  }
  async function evaluate(expression) {
    const result = await cdp("Runtime.evaluate", { expression, returnByValue: true });
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || expression);
    return result.result.value;
  }
  const selector = value => `document.querySelector(${JSON.stringify(value)})`;
  const click = async value => {
    await until(() => evaluate(`!!${selector(value)}`), value);
    await evaluate(`${selector(value)}.click()`);
  };
  const fill = (name, value) => evaluate(`${selector(`[name="${name}"]`)}.value = ${JSON.stringify(value)}`);
  const waitText = async text => {
    try {
      await until(() => evaluate(`document.body?.innerText.includes(${JSON.stringify(text)})`), text);
    } catch (error) {
      console.error(await evaluate("location.pathname + ' ' + document.body?.innerText.slice(0, 650)"));
      throw error;
    }
  };
  await cdp("Page.navigate", { url: origin });
  await waitText("Công nghệ");
  await until(() => evaluate("document.querySelectorAll('.product-card').length > 0"), "product cards");
  if (catalogOnly) {
    await cdp("Page.navigate", { url: `${origin}/products?category=Laptop` });
    await until(() => evaluate("document.querySelectorAll('.product-card').length === 12"), "laptop catalog first page");
    await cdp("Page.navigate", { url: `${origin}/product/${item.id}` });
    await waitText(item.title);
    await waitText("Thông số kỹ thuật");
    await waitText("Chưa mở bán");
    await until(() => evaluate("document.querySelector('.detail-grid img')?.naturalWidth > 0"), "stored product image");
    assert(!await evaluate("!!document.querySelector('.detail-grid .primary')"), "Reference product should have no purchase button");
    console.log("E2E passed: catalog → laptop category → verified image, specs, and reference-only product");
  } else {
  await fill("q", item.brand);
  await click(".site-search button");
  await waitText("Kết quả cho");
  await waitText(item.title);
  await click(`.product-card-link[href="/product/${item.id}"]`);
  await waitText("Thêm vào giỏ");
  if (item.source_url) {
    await waitText("Thông số kỹ thuật");
    const imageResult = await until(() => evaluate(`
      document.querySelector('.detail-grid img')?.naturalWidth > 0 ? 'source loaded'
        : document.querySelector('.detail-grid .product-image-unavailable') ? 'explicit unavailable state' : ''
    `), "source product image or unavailable state");
    console.log(`Product detail image: ${imageResult}`);
  }
  await click(".detail-grid a.secondary");
  await until(() => evaluate(`!!${selector('[name="username"]')}`), "login form");
  await fill("username", username);
  await fill("password", password);
  await click(".account form button");
  await waitText("Thêm vào giỏ");
  await click(".detail-grid button.primary");
  await waitText("Đã thêm vào");
  await click(".basket-link");
  await until(() => evaluate(`!!${selector('[name="recipient"]')}`), "checkout form");
  await fill("recipient", "Khách kiểm thử trình duyệt");
  await fill("phone", "0901234567");
  await fill("address", "12 Đường kiểm thử, Hà Nội");
  await click(".checkout-grid form button.primary");
  await waitText("Chờ xử lý");
  await cdp("Page.enable");
  socket.addEventListener("message", ({ data }) => {
    if (JSON.parse(data).method === "Page.javascriptDialogOpening") void cdp("Page.handleJavaScriptDialog", { accept: true });
  });
  await click(".record button.secondary");
  await waitText("Đã hủy");
  await click(".chat-launch");
  await until(() => evaluate(`!${selector(".assistant form button") }?.disabled && !!${selector(".assistant form button")}`), "assistant available");
  await evaluate(`(() => {
    const input = ${selector('.assistant input')};
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, 'laptop');
    input.dispatchEvent(new Event('input', {bubbles: true}));
  })()`);
  await click(".assistant form button");
  await waitText("Mình tìm được các mẫu phù hợp");
  assert(await evaluate("document.querySelectorAll('.exchange a').length > 0"), "Assistant recommendations");
  console.log("E2E passed: guest search → login → checkout → cancel → SSE recommendations");
  }
} finally {
  socket?.close();
  if (browser.pid && browser.exitCode === null) {
    const exited = once(browser, "exit");
    browser.kill();
    await Promise.race([exited, sleep(3000)]);
  }
  if (dirname(await realpath(profile)) === temp) {
    await rm(profile, { recursive: true, force: true, maxRetries: 3, retryDelay: 150 }).catch(() => {});
  }
}
