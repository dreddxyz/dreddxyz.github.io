"use strict";
const el = id => document.getElementById(id);
const form = document.querySelector("form");
const code = el("code");
const button = form.querySelector("button[type=submit]");
const ticket = document.querySelector(".ticket");
const pendingKey = "doorlist.pending.v1";
const authKey = "doorlist.desk.v1";
const hex = bytes => Array.from(bytes, n => n.toString(16).padStart(2, "0")).join("");
let busy = false, blocked = false, pending = null, version = 0, retries = 0, timer;
let token = "";
const scanner = window.DoorScanner?.mount({
  root: el("scanner"),
  onCode: value => check(value),
  onError: message => show("error", "!", "Scan failed", message),
});
function show(state, symbol, title, detail) {
  ticket.dataset.state = state;
  el("mark").textContent = symbol;
  el("result").textContent = title;
  el("info").textContent = detail;
}
function controls() {
  const locked = busy || blocked || !!pending;
  button.disabled = code.disabled = locked;
  scanner?.setDisabled(locked);
  el("recover").hidden = !pending || busy || blocked;
  el("rescan").hidden = !pending || busy || blocked || retries < 3;
}
function unavailable() {
  blocked = true;
  el("network").textContent = "Access denied";
  el("attendance").textContent = "—";
  show("error", "!", "Desk disconnected", "Pause entry. Open a new desk link from the organizer and allow session storage in this tab.");
  controls();
}
async function request(path, data) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), data?.code ? 18000 : 5000);
  try {
    const headers = {};
    if (token) headers.Authorization = "Bearer " + token;
    if (data) headers["Content-Type"] = "application/json";
    const response = await fetch(path, {method: data ? "POST" : "GET", headers,
      body: JSON.stringify(data), signal: controller.signal, cache: "no-store"});
    if (response.status === 401 || response.status === 403) unavailable();
    if (!response.ok) throw new Error("No verified response");
    const result = await response.json();
    if (!Number.isSafeInteger(result.attendance) || result.attendance < 0) throw new Error("Invalid count");
    return result;
  } finally {
    clearTimeout(timeout);
  }
}
async function refreshAttendance() {
  if (busy || blocked || document.hidden) return;
  const current = ++version;
  try {
    const data = await request("/attendance");
    if (version !== current || blocked) return;
    el("attendance").textContent = data.attendance;
    el("station").textContent = ["A","B"].includes(data.desk) ? "Desk " + data.desk : "Organizer desk";
    el("network").textContent = data.practice ? "Practice" : "Pudge Testnet";
  } catch {
    if (current !== version || blocked) return;
    el("attendance").textContent = "—";
    el("network").textContent = "Offline";
  }
}
function complete(data) {
  const details = {
    admitted: ["✓", "Entry granted", "Admit one guest."],
    recovered: ["↺", "Check-in recovered", "This desk recorded the check-in. Admit the original guest only if they’re still waiting."],
    already_entered: ["×", "Already checked in", "Do not admit this pass again."],
    denied: ["×", "Awaiting payment", "Ask the guest to check their payment."],
    unknown: ["?", "Pass not found", "Check the code on the guest’s pass."],
  };
  const [symbol, title, detail] = details[data.decision];
  let text = detail;
  if (data.admitted_at) {
    const desk = ["A", "B"].includes(data.desk) ? "Desk " + data.desk + " · " : "";
    text += "\n" + desk + new Date(data.admitted_at).toLocaleTimeString("en-GB");
  }
  sessionStorage.removeItem(pendingKey);
  pending = null;
  el("attendance").textContent = data.attendance;
  show(data.decision, symbol, title, text);
}
function waitForResult() {
  if (blocked) return;
  retries++;
  show("pending", "…", "Checking the result", retries < 3
    ? "No reply yet. Hold entry while we check the server."
    : "Still no confirmation. Hold entry. Recover the result or rescan the same pass.");
  if (retries < 3) timer = setTimeout(recover, retries * 1200);
}
async function recover() {
  if (!pending || busy || blocked) return;
  clearTimeout(timer);
  busy = true;
  version++;
  controls();
  try {
    const data = await request("/resolve", pending);
    if (["recovered", "already_entered"].includes(data.decision)) complete(data);
    else waitForResult();
  } catch {
    waitForResult();
  } finally {
    busy = false;
    controls();
    refreshAttendance();
  }
}
async function check(value) {
  if (busy || pending || blocked) return;
  if (!value) {
    code.value = "";
    code.reportValidity();
    return;
  }
  busy = true;
  version++;
  retries = 0;
  code.value = "";
  controls();
  show("pending", "…", "Checking pass", "Wait for confirmation before admitting the guest.");
  try {
    const digest = hex(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value))));
    const attempt = {digest, attempt_id: hex(crypto.getRandomValues(new Uint8Array(16)))};
    // A reload can look up this attempt, but cannot replay a bearer code.
    sessionStorage.setItem(pendingKey, JSON.stringify(attempt));
    pending = attempt;
    const data = await request("/check-in", {code: value, attempt_id: attempt.attempt_id});
    complete(data);
  } catch {
    if (pending) waitForResult();
    else unavailable();
  } finally {
    busy = false;
    controls();
  }
}
form.onsubmit = event => { event.preventDefault(); check(code.value.trim()); };
el("recover").onclick = recover;
el("rescan").onclick = () => {
  clearTimeout(timer);
  pending = null;
  sessionStorage.removeItem(pendingKey);
  controls();
  show("ready", "…", "Rescan the same pass", "The first check may have gone through. Confirm with the organizer.");
};
function ready() {
  if (!busy && !pending && !blocked) show("ready", "···", "Ready to scan", "Wait for confirmation before admitting the guest.");
}
code.addEventListener("input", ready);
el("scanner").addEventListener("click", ready, true);
function resume() {
  if (document.hidden) return;
  if (pending) recover();
  else refreshAttendance();
}
try {
  const fragment = location.hash.slice(1);
  if (fragment) {
    history.replaceState(null, "", location.pathname);
    if (!/^[\w-]{43}$/.test(fragment)) throw new Error("Invalid pairing link");
    sessionStorage.setItem(authKey, fragment);
  }
  token = sessionStorage.getItem(authKey) || "";
  pending = JSON.parse(sessionStorage.getItem(pendingKey) || "null");
  if (pending) show("pending", "…", "Checking the result", "Wait for the server to respond.");
  controls();
  resume();
} catch { unavailable(); }
window.addEventListener("online", resume);
document.addEventListener("visibilitychange", resume);
setInterval(refreshAttendance, 5000);
