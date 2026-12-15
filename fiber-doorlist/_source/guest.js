const el = id => document.getElementById(id);
const key = "fiber-doorlist-guest-v1";
let token;
let status = "New";
let pendingUntil = 0;
let busy = false;

const views = {
  New: ["Получить билет", "Стоимость участия — 1 тестовый CKB.", "Получить билет", "Ожидает оформления"],
  Open: ["Оплата билета", "Можно оплатить с локального тестового кошелька или скопировать счёт для своего.", "Оплатить 1 тестовый CKB", "Ожидает оплаты"],
  Sending: ["Проверяем оплату", "Ждём подтверждения от узла организатора.", "", "Платёж обрабатывается"],
  Received: ["Проверяем оплату", "Ждём подтверждения от узла организатора.", "", "Платёж обрабатывается"],
  Paid: ["Билет готов", "Покажите код организатору. Билет сохранится в этом браузере.", "", "Оплачен"],
  Used: ["Вы уже вошли", "Организатор зарегистрировал вход по этому билету.", "Получить другой билет", "Использован"],
  Expired: ["Срок счёта истёк", "Для оплаты получите новый билет.", "Получить новый билет", "Счёт истёк"],
  Cancelled: ["Счёт отменён", "Для оплаты получите новый билет.", "Получить новый билет", "Счёт отменён"],
  Unknown: ["Билет не найден", "Получите новый билет для этого воркшопа.", "Получить новый билет", "Билет не найден"],
};

function render(data) {
  status = data.status;
  if (status === "Open" && Date.now() < pendingUntil) status = "Sending";
  const [title, help, action, label] = views[status];
  el("title").textContent = title;
  el("help").textContent = help;
  el("action").textContent = action;
  el("action").hidden = !action;
  el("state").textContent = label;
  document.querySelector(".ticket").dataset.state = status;
  el("external").hidden = status !== "Open";
  el("invoice").value = data.invoice || "";
  el("pass").hidden = status !== "Paid";
  el("entry").value = data.code || "";
  el("hint").hidden = status === "Paid";
  el("hint").textContent = data.admitted_at
    ? "Время входа — " + new Date(data.admitted_at).toLocaleTimeString("ru-RU")
    : "Код появится после оплаты.";
}

async function request(path) {
  if (busy) return;
  busy = true;
  el("action").disabled = true;
  try {
    const response = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({code: token})});
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (data.status === "Sending") pendingUntil = Date.now() + 90000;
    render(data);
    if (el("feedback").dataset.error) {
      el("feedback").textContent = "";
      delete el("feedback").dataset.error;
    }
  } catch {
    el("feedback").textContent = "Не удалось получить ответ. Проверяем состояние билета.";
    el("feedback").dataset.error = "true";
  } finally {
    busy = false;
    el("action").disabled = false;
  }
}

el("action").onclick = async () => {
  if (status === "Open") return request("/pay");
  if (!token || ["Used", "Expired", "Cancelled", "Unknown"].includes(status)) {
    token = Array.from(crypto.getRandomValues(new Uint8Array(32)), n => n.toString(16).padStart(2, "0")).join("");
    localStorage.setItem(key, token);
  }
  pendingUntil = 0;
  await request("/reserve");
};

async function copy(field) {
  const input = el(field);
  try {
    await navigator.clipboard.writeText(input.value);
    el("feedback").textContent = field === "entry" ? "Код скопирован." : "Счёт скопирован.";
  } catch {
    input.focus();
    input.select();
    el("feedback").textContent = "Скопируйте выделенный текст.";
  }
}
el("copyInvoice").onclick = () => copy("invoice");
el("copyCode").onclick = () => copy("entry");

token = localStorage.getItem(key);
if (token) request("/status");
else el("action").disabled = false;
setInterval(() => {
  if (!document.hidden && token && !["Used", "Expired", "Cancelled", "Unknown"].includes(status)) {
    request("/status");
  }
}, 3000);
