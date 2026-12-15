/* Integration smoke test. Needs playwright-core and a local Chromium executable.
   The server owns a temporary database. No live camera, RPC, or payments. */
const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const {once} = require("node:events");
const {chromium} = require("playwright-core");
const {test} = require("node:test");
const path = require("node:path");

test("pair two separate browsers, scan QR and recover a lost committed reply", async t => {
  const port = Number(process.env.SMOKE_PORT || 19341);
  const local = "http://127.0.0.1:" + port;
  const server = spawn(process.env.PYTHON || "python3",
    ["phones.py", "--practice", "--pair-port", String(port), "--port", String(port+1)],
    {cwd:__dirname, stdio:["ignore","pipe","ignore"]});
  t.after(() => server.kill());
  await Promise.race([once(server.stdout,"data"), once(server,"exit").then(() => {throw Error("Practice failed to start")})]);
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN,headless:true});
  t.after(() => browser.close());
  const errors = [];
  async function page(width) {
    const p = await browser.newPage({viewport:{width,height:820}});
    p.setDefaultTimeout(4500);
    p.on("pageerror",err => errors.push(String(err)));
    return p;
  }
  const pair = await page(1100);
  await pair.goto(local);
  await pair.waitForSelector("#passes article:nth-child(20)");
  assert.equal(await pair.getAttribute("html", "lang"), "en");
  assert.equal(await pair.innerText("h1"), "Pair desks");
  const links = await pair.locator("#pairs a").evaluateAll(items => items.map(a => a.href));
  const codes = await pair.locator("#passes code").allTextContents();
  assert.equal(links.length,2);
  assert.equal(codes.length,20);
  const a = await page(360), b = await page(390);
  const state = (p,name) => p.waitForSelector('.ticket[data-state="'+name+'"]');
  async function scan(p, i) {
    await p.fill("#code",codes[i]);
    await p.click("button[type=submit]");
  }
  async function photo(p, i) {
    const buffer = await pair.locator("#passes img").nth(i).screenshot();
    await p.locator("input[type=file]").setInputFiles({name:"pass.png",mimeType:"image/png",buffer});
  }
  const count = (p,n) => p.waitForFunction(n => document.querySelector("#attendance").textContent === String(n),n);
  await Promise.all([a.goto(links[0]),b.goto(links[1])]);
  await Promise.all([count(a,0),count(b,0)]);
  assert(!a.url().includes("#"));
  assert.equal(await a.innerText("#station"),"Desk A");
  assert.equal(await b.innerText("#station"),"Desk B");
  for (const p of [a,b]) {
    assert.equal(await p.innerText("#network"),"Practice");
    assert.equal(await p.getAttribute("html", "lang"), "en");
    assert.equal(await p.innerText("#scanner button:first-child"), "Scan QR");
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
  }
  await photo(a,0);
  await state(a,"admitted");
  assert.equal(await a.innerText("#result"), "Entry granted");
  await scan(b,0);
  await state(b,"already_entered");
  assert.equal(await b.innerText("#result"), "Already checked in");
  assert.match(await b.innerText("#info"),/Desk A/);
  await count(b,1);
  // Drop only the response after the real HTTP handler committed the entry.
  await a.route("**/check-in",async r=>{
    const response = await r.fetch();
    assert.equal((await response.json()).decision,"admitted");
    await r.abort();
  },{times:1});
  await a.route("**/resolve", r=>r.abort());
  await photo(a,1);
  await a.waitForSelector("#recover:visible");
  assert.equal(await a.evaluate(code=>JSON.stringify(sessionStorage).includes(code),codes[1]),false);
  await scan(b,1);
  await state(b,"already_entered");
  await count(b,2);
  await a.unroute("**/resolve");
  await a.reload();
  await state(a,"recovered");
  assert.equal(await a.innerText("#result"), "Check-in recovered");
  await count(a,2);
  assert.equal(await a.evaluate(()=>sessionStorage.getItem("doorlist.pending.v1")),null);
  if (process.env.SMOKE_SCREEN) await a.screenshot({path:path.resolve(process.env.SMOKE_SCREEN)});
  await scan(a,1);
  await state(a,"already_entered");
  await count(a,2);
  // A dropped request that never reached the server must not admit anyone.
  await a.route("**/check-in",r=>r.abort(),{times:1});
  await scan(a,2);
  await a.waitForSelector("#recover:visible");
  await a.click("#recover");
  await a.waitForSelector("#recover:visible");
  await a.click("#recover");
  await a.waitForSelector("#rescan:visible");
  await count(a,2);
  await a.click("#rescan");
  await scan(a,2);
  await state(a,"admitted");
  await count(a,3);
  // Feed a generated ticket into a browser MediaStream. No hardware permissions.
  const source = await pair.locator("#passes img").nth(3).getAttribute("src");
  await b.evaluate(async url => {
    const image = new Image();
    image.src = url;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = image.naturalWidth;
    const ctx = canvas.getContext("2d");
    navigator.mediaDevices.getUserMedia = async () => {
      const stream = canvas.captureStream(10);
      window.track = stream.getVideoTracks()[0];
      const id = setInterval(() => {
        if (window.track.readyState === "ended") clearInterval(id);
        else ctx.drawImage(image, 0, 0);
      }, 100);
      return stream;
    };
  }, source);
  await b.click("#scanner button:first-child");
  await state(b,"admitted");
  await count(b,4);
  assert.equal(await b.evaluate(()=>window.track.readyState),"ended");
  await b.evaluate(()=>{navigator.mediaDevices.getUserMedia = async () => {throw Error("Denied")};});
  await b.click("#scanner button:first-child");
  await state(b,"error");
  await scan(b,3);
  await state(b,"already_entered");
  await count(b,4);
  assert.deepEqual(errors,[]);
});
