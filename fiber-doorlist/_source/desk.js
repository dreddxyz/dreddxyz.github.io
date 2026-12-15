const form = document.querySelector("form");
const code = document.querySelector("#code");
const button = form.querySelector("button");
const ticket = document.querySelector(".ticket");
const result = document.querySelector("#result");
const info = document.querySelector("#info");
const mark = document.querySelector("#mark");
const attendance = document.querySelector("#attendance");
let attendanceVersion = 0;
async function refreshAttendance() {
  const version = ++attendanceVersion;
  try {
    const response = await fetch("/attendance");
    if (!response.ok) throw new Error("Attendance unavailable");
    const data = await response.json();
    if (version === attendanceVersion) attendance.textContent = data.attendance;
  } catch {
    if (version === attendanceVersion) attendance.textContent = "—";
  }
}
window.addEventListener("focus", refreshAttendance);
refreshAttendance();

function show(state, symbol, title, detail) {
  ticket.dataset.state = state;
  mark.textContent = symbol;
  result.textContent = title;
  info.textContent = detail;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (button.disabled) return;
  const value = code.value.trim();
  if (!value) {
    code.value = "";
    code.reportValidity();
    return;
  }
  button.disabled = true;
  code.readOnly = true;
  show("pending", "…", "Проверяем билет", "Дождитесь результата.");
  try {
    const response = await fetch("/check-in", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({code: value}),
    });
    if (!response.ok) throw new Error("Check-in unavailable");
    const data = await response.json();
    attendanceVersion++;
    attendance.textContent = data.attendance;
    const details = {
      admitted: ["✓", "Можно пропустить гостя."],
      already_entered: ["↺", "Первый вход уже зарегистрирован."],
      denied: ["×", "Попросите гостя проверить оплату."],
      unknown: ["?", "Сверьте код с билетом гостя."],
    };
    const [symbol, detail] = details[data.decision];
    let text = detail;
    if (data.admitted_at) {
      text += " Время входа — " + new Date(data.admitted_at).toLocaleTimeString("ru-RU") + ".";
    }
    show(data.decision, symbol, data.message, text);
  } catch {
    refreshAttendance();
    show("error", "!", "Статус неизвестен", "Проверьте соединение и предъявите тот же билет ещё раз.");
  } finally {
    code.readOnly = false;
    button.disabled = false;
    code.focus();
    code.select();
  }
});

code.addEventListener("input", () => {
  show("ready", "···", "Ждём билет", "Нажмите «Проверить билет» для проверки кода.");
});
