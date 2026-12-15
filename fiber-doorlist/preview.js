const guest = document.getElementById("guest-action");
const check = document.getElementById("check");
const code = document.getElementById("code");
const drop = document.getElementById("drop");
const desks = document.querySelectorAll("[data-desk]");
const qrBox = document.querySelector(".demo-qr");
const qrCanvas = document.getElementById("qr");
const reset = document.getElementById("reset");
const passStatus = document.getElementById("pass-status");
const states = {
  new: "Reserve a seat to get a sample invoice.",
  open: "Sample invoice open · 1 test CKB",
  paid: "Paid in preview. Check this pass at either desk.",
  waiting: "Waiting for the desk to confirm.",
  used: "Checked in at {time}."
};
const deskCopy = {
  new: ["Check a pass", "Reserve the guest pass to start checking it."],
  open: ["Ready to check", "Try checking before and after payment."],
  paid: ["Ready to check", "Check the pass or simulate a reply lost after check-in."],
  unpaid: ["Awaiting payment", "This invoice is still open. The guest cannot enter."],
  ok: ["Entry granted", "Desk {desk} admitted this pass at {time}. Try it at the other desk."],
  other: ["Check the pass", "Both desks share the guest list."],
  pending: ["Reply lost", "Hold entry until you recover the result of this check."],
  recovered: ["Check-in recovered", "Desk {desk} logged this check at {time}. The count stayed the same."],
  used: ["Already checked in", "First entry at {time}, desk {desk}. No re-entry."]
};
const storageKey = "fiber-doorlist:walkthrough:v1";
let state = "new", decision = "new", admittedAt = "", passCode = "", attendance = 0;
let desk = "A", firstDesk = "", replyLost = false;

function saveWalkthrough() {
  try {
    sessionStorage.setItem(storageKey, JSON.stringify({state, decision, admittedAt, passCode, attendance,
      desk, firstDesk, replyLost}));
  } catch { /* The walkthrough still works in memory when storage is disabled. */ }
}
function restoreWalkthrough() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey));
    if (!saved || !["new", "open", "paid", "used"].includes(saved.state) || !Object.hasOwn(deskCopy, saved.decision)
      || !Number.isSafeInteger(saved.attendance) || saved.attendance < 0
      || typeof saved.passCode !== "string" || typeof saved.admittedAt !== "string"
      || (["paid","used"].includes(saved.state) && !/^DEMO-[0-9A-F]{8}$/.test(saved.passCode))) return;
    ({state, decision, admittedAt, passCode, attendance} = saved);
    desk = saved.desk === "B" ? "B" : "A";
    firstDesk = state === "used" ? (saved.firstDesk === "B" ? "B" : "A") : "";
    replyLost = state === "used" && saved.replyLost === true;
    if (replyLost && firstDesk === desk) decision = "pending";
  } catch { /* Start a fresh walkthrough when no usable snapshot is available. */ }
}

function formatEntry(text) {
  return text.replace("{time}", admittedAt).replace("{desk}", firstDesk);
}
function renderQr() {
  qrBox.hidden = !passCode || typeof window.qrcode !== "function";
  if (qrBox.hidden || qrCanvas.dataset.pass === passCode) return;
  const qr = window.qrcode(0, "M");
  qr.addData("fiber-doorlist:demo:" + passCode, "Byte");
  qr.make();
  const count = qr.getModuleCount();
  const unit = 8;
  qrCanvas.width = qrCanvas.height = (count + 8) * unit;
  const ctx = qrCanvas.getContext("2d");
  if (!ctx) { qrBox.hidden = true; return; }
  ctx.fillStyle = "white";
  ctx.fillRect(0, 0, qrCanvas.width, qrCanvas.height);
  ctx.fillStyle = "#18131e";
  for (let row = 0; row < count; row++) {
    for (let col = 0; col < count; col++) {
      if (qr.isDark(row, col)) ctx.fillRect((col + 4) * unit, (row + 4) * unit, unit, unit);
    }
  }
  qrCanvas.dataset.pass = passCode;
}
document.getElementById("qr-library").addEventListener("load", renderQr);
function renderTicket() {
  const waiting = decision === "pending";
  const steps = document.querySelectorAll(".journey li");
  const progress = replyLost ? 2 : {new:0, open:1, paid:2, used:3}[state];
  steps.forEach((step, index) => {
    step.classList.toggle("complete", index < progress);
    if (index === progress) step.setAttribute("aria-current", "step");
    else step.removeAttribute("aria-current");
  });
  document.querySelector(".pass-stage").dataset.pass = replyLost ? "paid" : state;
  document.getElementById("ticket-mark").textContent = state === "used" && !replyLost ? "✓" : "F";
  passStatus.textContent = formatEntry(states[replyLost ? "waiting" : state]);
  guest.textContent = state === "new" ? "Reserve pass" : "Simulate payment";
  check.disabled = state === "new";
  check.textContent = waiting ? "Recover result" : "Check this pass";
  desks.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.desk === desk)));
  drop.disabled = state !== "paid";
  reset.hidden = state === "new" && attendance === 0;
  document.getElementById("attendance").textContent = waiting ? "—" : attendance;
  document.getElementById("next-guest").hidden = state !== "used" || replyLost;
  code.textContent = passCode;
  code.hidden = !passCode;
  renderQr();
  guest.hidden = state === "paid" || state === "used";
  document.querySelector(".desk").dataset.state = decision;
  document.getElementById("decision").textContent = formatEntry(deskCopy[decision][0]);
  document.getElementById("detail").textContent = formatEntry(deskCopy[decision][1]) +
    (replyLost && !waiting ? ` Recover at desk ${firstDesk}.` : "");
}
guest.addEventListener("click", () => {
  if (state === "new") state = "open";
  else if (state === "open") {
    state = "paid";
    passCode = "DEMO-" + crypto.randomUUID().slice(0, 8).toUpperCase();
  }
  decision = state;
  saveWalkthrough();
  renderTicket();
});
desks.forEach(button => button.addEventListener("click", () => {
  if (desk === button.dataset.desk) return;
  desk = button.dataset.desk;
  if (state === "used") decision = replyLost && firstDesk === desk ? "pending" : "other";
  else decision = state;
  saveWalkthrough();
  renderTicket();
}));
function checkPass(loseReply) {
  if (state === "open") decision = "unpaid";
  else if (state === "paid") {
    admittedAt = new Date().toLocaleTimeString("en-GB", {hour12:false});
    state = "used";
    attendance++;
    firstDesk = desk;
    replyLost = loseReply;
    decision = loseReply ? "pending" : "ok";
  } else if (replyLost && firstDesk === desk) {
    replyLost = false;
    decision = "recovered";
  } else if (state === "used") decision = "used";
  saveWalkthrough();
  renderTicket();
}
check.addEventListener("click", () => checkPass(false));
drop.addEventListener("click", () => {
  checkPass(true);
  check.focus({preventScroll:true});
});
function clearGuest() {
  state = decision = "new";
  firstDesk = "";
  replyLost = false;
  admittedAt = passCode = "";
  saveWalkthrough();
  renderTicket();
  guest.focus({preventScroll:true});
}
document.getElementById("next-guest").addEventListener("click", clearGuest);
reset.addEventListener("click", () => {
  attendance = 0;
  desk = "A";
  clearGuest();
});
const video = document.querySelector("video");
const retryVideo = document.getElementById("retry-video");
let mediaState = video.error ? "error" : "ready";
let waitingTimer;
function renderMedia() {
  const message = document.getElementById("media-message");
  message.hidden = mediaState === "ready";
  retryVideo.hidden = mediaState !== "error";
  message.dataset.state = mediaState;
  document.getElementById("media-label").textContent = mediaState === "error"
    ? "The video couldn’t load. Try again or open the video below."
    : mediaState === "waiting" ? "Loading testnet recording…" : "";
}
function setMediaState(state) {
  clearTimeout(waitingTimer);
  mediaState = state;
  renderMedia();
}
function waitForVideo() {
  clearTimeout(waitingTimer);
  if (!video.error && !video.paused && video.readyState < 3)
    waitingTimer = setTimeout(() => setMediaState("waiting"), 250);
}
["play", "waiting", "stalled"].forEach(event => video.addEventListener(event, waitForVideo));
["playing", "canplay", "pause", "ended"].forEach(event => video.addEventListener(event, () => {
  if (!video.error) setMediaState("ready");
}));
video.addEventListener("error", () => setMediaState("error"));
retryVideo.addEventListener("click", () => {
  setMediaState("waiting");
  video.load();
  video.play().catch(() => setMediaState(video.error ? "error" : "ready"));
});
restoreWalkthrough();
renderTicket();
renderMedia();
document.getElementById("walkthrough").disabled = false;
