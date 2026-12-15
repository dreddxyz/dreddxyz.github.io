/* Run with node --test test_qr.cjs. No camera, npm, or network needed. */
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const qrcode = require("./vendor/qrcode.js");
const jsQR = require("./vendor/jsQR.js");
const pass = "1234567890abcdef".repeat(2);

function harness() {
  const elements = {};
  const root = {classList: {add() {}}, append(el) { elements[el.tag] = el; }};
  const listeners = {};
  const addEventListener = (name, fn) => {listeners[name] = fn;};
  const frame = {
    fillRect(x, y, w, h) {
      const row = canvas.width;
      if (this.fillStyle === "#fff") this.data = new Uint8ClampedArray(row * row * 4).fill(255);
      for (let j = y; j < y + h; j++) {
        const offset = (j * row + x) * 4;
        this.data.fill(this.fillStyle === "#fff" ? 255 : 0, offset, offset + 4 * w);
      }
    },
    drawImage() {},
    getImageData(x, y, width, height) { return {data: this.data, width, height}; },
  };
  const canvas = {getContext() {return frame;}};
  const document = {
    addEventListener,
    createElement(tag) {
      if (tag === "canvas") return {getContext() {return frame;}};
      return {tag, setAttribute() {}};
    },
    getElementById(id) { return id === "pass-qr" ? canvas : elements[id] ||= {dataset: {}}; },
    querySelector() {return {dataset: {}};},
  };
  const window = {qrcode, jsQR, addEventListener};
  const navigator = {mediaDevices: {}};
  const env = vm.createContext({document, window, navigator, localStorage: {getItem() {}},
    setInterval() {}, clearTimeout, setTimeout, createImageBitmap: async () => ({width: canvas.width,
      height: canvas.height, close() {}})});
  const load = name => vm.runInContext(fs.readFileSync(path.join(__dirname, name), "utf8"), env);
  load("guest.js");
  load("scanner.js");
  const codes = [], errors = [], buttons = [];
  const append = root.append;
  root.append = el => {append(el); if (el.tag === "button") buttons.push(el);};
  const scanner = window.DoorScanner.mount({root, onCode: code => codes.push(code), onError: e => errors.push(e)});
  const file = elements.input;
  const choose = async () => {file.files = [{type: "image/png", size: 100}]; await file.onchange();};
  const live = (stream) => {
    Object.assign(elements.video, {readyState: 4, videoWidth: canvas.width,
      videoHeight: canvas.height, play: async () => {}});
    navigator.mediaDevices.getUserMedia = async () => stream;
    return buttons[0].onclick();
  };
  const paid = code => env.render({status: "Paid", code});
  return {canvas, codes, errors, scanner, choose, live, env, paid, window, elements};
}

test("Guest renders only after payment, the actual QR decodes, then Used clears it", async () => {
  const h = harness();
  h.env.render({status: "Open", code: pass});
  assert.equal(h.canvas.hidden, true);
  assert.equal(h.elements.entry.value, "");
  h.paid(pass);
  assert.equal(h.canvas.hidden, false);
  await h.choose();
  assert.deepEqual(h.codes, [pass]);
  assert.deepEqual(h.errors, []);
  h.env.render({status: "Used"});
  assert.equal(h.canvas.hidden, true);
  assert.equal(h.elements.entry.value, "");
});

test("Camera reads an actual QR once and stops all tracks before another scan", async () => {
  const h = harness();
  h.paid(pass);
  let stopped = 0;
  const tracks = () => [{stop() {stopped++;}}];
  await h.live({getTracks: tracks, getVideoTracks: tracks});
  assert.equal(stopped, 1);
  assert.equal(h.elements.video.hidden, true);
  assert.deepEqual(h.codes, [pass]);
});

test("Stopping while permission is pending releases the late camera stream", async () => {
  const h = harness();
  let stopped = false, release;
  const pending = h.live(new Promise(resolve => {release = resolve;}));
  h.scanner.setDisabled(true);
  release({getTracks: () => [{stop() {stopped = true;}}]});
  await pending;
  assert.equal(stopped, true);
  assert.deepEqual(h.codes, []);
});

test("Foreign QR, demo pass and malformed payload never reach check-in", async () => {
  const h = harness();
  h.paid(pass);
  for (const data of ["https://example.org", "fiber-doorlist:demo:" + pass, "fiber-doorlist:v1:bad"]) {
    h.window.jsQR = () => ({data});
    await h.choose();
  }
  assert.equal(h.errors.length, 3);
  assert.deepEqual(h.codes, []);
});

test("A missing QR encoder leaves the text fallback available", () => {
  const h = harness();
  delete h.window.qrcode;
  h.paid(pass);
  assert.equal(h.canvas.hidden, true);
  assert.equal(h.elements.entry.value, pass);
});

