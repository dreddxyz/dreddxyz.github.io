const guest = document.getElementById("guest-action");
const check = document.getElementById("check");
const code = document.getElementById("code");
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
  paid: ["Paid in preview. Present this code at the door.", "Оплата подтверждена в демо. Покажите код на входе."],
  used: ["Checked in at {time}.", "Время входа — {time}."]
};
const deskCopy = {
  new: [["Check a pass", "Проверка билета"], ["Reserve the guest pass to start checking it.", "Для начала получите билет гостя."]],
  open: [["Ready to check", "Можно проверить билет"], ["Try checking before and after payment.", "Проверьте билет до и после оплаты."]],
  paid: [["Ready to check", "Можно проверить билет"], ["Check the code on this guest pass.", "Проверьте код на билете гостя."]],
  unpaid: [["Awaiting payment", "Ожидает оплаты"], ["This invoice is still open. The guest cannot enter.", "Счёт пока открыт. Вход доступен после оплаты."]],
  ok: [["Entry granted", "Вход разрешён"], ["Admitted at {time}. Try the same pass again.", "Гость вошёл в {time}. Проверьте этот билет ещё раз."]],
  used: [["Already checked in", "Гость уже вошёл"], ["First admitted at {time}. A second entry is blocked.", "Первый вход в {time}. Повторный вход по билету закрыт."]]
};
const storageKey = "fiber-doorlist:walkthrough:v1";
let state = "new", decision = "new", admittedAt = "", passCode = "", attendance = 0;
let language = new URL(location.href).searchParams.get("lang") === "ru" ? "ru" : "en";

function saveWalkthrough() {
  try {
    sessionStorage.setItem(storageKey, JSON.stringify({state, decision, admittedAt, passCode, attendance}));
  } catch { /* The walkthrough still works in memory when storage is disabled. */ }
}
function restoreWalkthrough() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey));
    if (!saved || !Object.hasOwn(states, saved.state) || !Object.hasOwn(deskCopy, saved.decision)
      || !Number.isSafeInteger(saved.attendance) || saved.attendance < 0
      || typeof saved.passCode !== "string" || typeof saved.admittedAt !== "string") return;
    ({state, decision, admittedAt, passCode, attendance} = saved);
  } catch { /* Start a fresh walkthrough when no usable snapshot is available. */ }
}

function translate(pair) {
  return pair[language === "ru" ? 1 : 0].replace("{time}", admittedAt);
}
function renderTicket() {
  passStatus.textContent = translate(states[state]);
  guest.textContent = translate(state === "new" ? ["Reserve pass", "Получить билет"] : ["Simulate payment", "Имитировать оплату"]);
  check.disabled = state === "new";
  reset.hidden = state === "new" && attendance === 0;
  document.getElementById("attendance").textContent = attendance;
  document.getElementById("next-guest").hidden = state !== "used";
  code.textContent = passCode;
  code.hidden = !passCode;
  guest.hidden = state === "paid" || state === "used";
  document.querySelector(".desk").dataset.state = decision;
  document.getElementById("decision").textContent = translate(deskCopy[decision][0]);
  document.getElementById("detail").textContent = translate(deskCopy[decision][1]);
}
function renderLanguage() {
  document.documentElement.lang = language;
  document.title = translate(["Fiber Doorlist — Workshop check-in", "Fiber Doorlist — Вход на воркшоп"]);
  meta.content = translate([enDescription, "Билет на воркшоп с оплатой через Fiber и однократным входом. Видео из тестовой сети Pudge и интерактивное демо."]);
  document.querySelector("video").setAttribute("aria-label", translate(["Fiber Doorlist demonstration on Pudge testnet", "Демонстрация Fiber Doorlist в тестовой сети Pudge"]));
  document.querySelector("nav").setAttribute("aria-label", translate(["Navigation", "Навигация"]));
  staticCopy.forEach(item => { item.node.textContent = item[language]; });
  document.querySelectorAll("[data-lang]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.lang === language)));
  renderTicket();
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
check.addEventListener("click", () => {
  if (state === "open") decision = "unpaid";
  else if (state === "paid") {
    admittedAt = new Date().toLocaleTimeString(language === "ru" ? "ru-RU" : "en-GB", {hour12:false});
    state = "used";
    attendance++;
    decision = "ok";
  } else if (state === "used") decision = "used";
  saveWalkthrough();
  renderTicket();
});
function clearGuest() {
  state = decision = "new";
  admittedAt = passCode = "";
  saveWalkthrough();
  renderTicket();
  guest.focus({preventScroll:true});
}
document.getElementById("next-guest").addEventListener("click", clearGuest);
reset.addEventListener("click", () => {
  attendance = 0;
  clearGuest();
});
restoreWalkthrough();
renderLanguage();
