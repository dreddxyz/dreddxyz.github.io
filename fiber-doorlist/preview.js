const guest = document.getElementById("guest-action");
const check = document.getElementById("check");
const code = document.getElementById("code");
const drop = document.getElementById("drop");
const desks = document.querySelectorAll("[data-desk]");
const qrBox = document.querySelector(".demo-qr");
const qrCanvas = document.getElementById("qr");
const reset = document.getElementById("reset");
const passStatus = document.getElementById("pass-status");
const staticCopy = [...document.querySelectorAll("[data-ru]")].map(node => ({
  node, en: node.textContent, ru: node.dataset.ru
}));
const meta = document.querySelector('meta[name="description"]');
const enDescription = meta.content;
const states = {
  new: ["Reserve a seat to get a sample invoice.", "Получите билет, чтобы открыть тестовый счёт."],
  open: ["Sample invoice open · 1 test CKB", "Открыт тестовый счёт · 1 тестовый CKB"],
  paid: ["Paid in preview. Check this pass at either desk.", "Билет оплачен в демо. Проверьте его на любой стойке."],
  waiting: ["Waiting for the desk to confirm.", "Ждём подтверждения от стойки."],
  used: ["Checked in at {time}.", "Время входа — {time}."]
};
const deskCopy = {
  new: [["Check a pass", "Проверка билета"], ["Reserve the guest pass to start checking it.", "Для начала получите билет гостя."]],
  open: [["Ready to check", "Можно проверить билет"], ["Try checking before and after payment.", "Проверьте билет до и после оплаты."]],
  paid: [["Ready to check", "Билет готов"], ["Check the pass or simulate a reply lost after check-in.", "Проверьте билет или смоделируйте потерю ответа."]],
  unpaid: [["Awaiting payment", "Ожидает оплаты"], ["This invoice is still open. The guest cannot enter.", "Счёт пока открыт. Вход доступен после оплаты."]],
  ok: [["Entry granted", "Вход разрешён"], ["Desk {desk} admitted this pass at {time}. Try it at the other desk.", "Стойка {desk} отметила вход в {time}. Проверьте билет на другой стойке."]],
  other: [["Check the pass", "Проверка билета"], ["Both desks share the guest list.", "У стоек общий список."]],
  pending: [["Reply lost", "Ответ потерян"], ["Hold entry until you recover the result of this check.", "До восстановления ответа гостя не пропускайте."]],
  recovered: [["Check-in recovered", "Запись найдена"], ["Desk {desk} logged this check at {time}. The count stayed the same.", "Стойка {desk} отметила вход в {time}. Счётчик не изменился."]],
  used: [["Already checked in", "Гость уже вошёл"], ["First entry at {time}, desk {desk}. No re-entry.", "Вход в {time}, стойка {desk}. Повторный вход закрыт."]]
};
const storageKey = "fiber-doorlist:walkthrough:v1";
let state = "new", decision = "new", admittedAt = "", passCode = "", attendance = 0;
let desk = "A", firstDesk = "", replyLost = false;
let language = new URL(location.href).searchParams.get("lang") === "ru" ? "ru" : "en";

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

function translate(pair) {
  return pair[language === "ru" ? 1 : 0].replace("{time}", admittedAt).replace("{desk}", firstDesk);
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
  passStatus.textContent = translate(states[replyLost ? "waiting" : state]);
  guest.textContent = translate(state === "new" ? ["Reserve pass", "Получить билет"] : ["Simulate payment", "Имитировать оплату"]);
  check.disabled = state === "new";
  check.textContent = translate(waiting ? ["Recover result", "Восстановить ответ"] : ["Check this pass", "Проверить билет"]);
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
  document.getElementById("decision").textContent = translate(deskCopy[decision][0]);
  document.getElementById("detail").textContent = translate(deskCopy[decision][1]) +
    (replyLost && !waiting ? translate([" Recover at desk {desk}.", " Вернитесь на стойку {desk}."]) : "");
}
function renderLanguage() {
  document.documentElement.lang = language;
  document.title = translate(["Fiber Doorlist — Workshop check-in", "Fiber Doorlist — Вход на воркшоп"]);
  meta.content = translate([enDescription, "Билет на воркшоп с оплатой через Fiber и однократным входом. Видео из тестовой сети Pudge и интерактивное демо."]);
  document.querySelector("video").setAttribute("aria-label", translate(["Fiber Doorlist demonstration on Pudge testnet", "Демонстрация Fiber Doorlist в тестовой сети Pudge"]));
  document.querySelector("nav").setAttribute("aria-label", translate(["Navigation", "Навигация"]));
  document.getElementById("desks").setAttribute("aria-label", translate(["Organizer desk", "Стойка организатора"]));
  staticCopy.forEach(item => { item.node.textContent = item[language]; });
  document.querySelectorAll("[data-lang]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.lang === language)));
  renderTicket();
  renderMedia();
}
document.querySelectorAll("[data-lang]").forEach(b => b.addEventListener("click", () => {
  language = b.dataset.lang;
  const url = new URL(location.href);
  url.searchParams.set("lang", language);
  history.replaceState(null, "", url);
  renderLanguage();
}));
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
    admittedAt = new Date().toLocaleTimeString(language === "ru" ? "ru-RU" : "en-GB", {hour12:false});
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
    ? translate(["The video couldn’t load. Try again or open the video below.", "Видео не загрузилось. Попробуйте ещё раз или откройте его по ссылке ниже."])
    : mediaState === "waiting" ? translate(["Loading testnet recording…", "Загружаем запись из тестовой сети…"]) : "";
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
renderLanguage();
document.getElementById("walkthrough").disabled = false;
