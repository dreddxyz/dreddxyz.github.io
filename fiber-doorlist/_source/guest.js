const el = id => document.getElementById(id);
const key = "fiber-doorlist-guest-v1";
let token;
let status = "New";
let pendingUntil = 0;
let busy = false;

const views = {
  New: ["Reserve pass", "A workshop seat costs 1 test CKB.", "Reserve pass", "Not reserved"],
  Open: ["Pay for your pass", "Pay from the local test wallet or copy the invoice to your own wallet.", "Pay 1 test CKB", "Awaiting payment"],
  Sending: ["Confirming payment", "Waiting for the organizer’s Fiber node to confirm payment.", "", "Payment processing"],
  Received: ["Confirming payment", "Waiting for the organizer’s Fiber node to confirm payment.", "", "Payment processing"],
  Paid: ["Your pass is ready", "Show this code at the door. Keep it private. Only the first check grants entry.", "", "Paid"],
  Used: ["Already checked in", "This pass has already been used.", "Reserve another pass", "Used"],
  Expired: ["Invoice expired", "Reserve a new pass to pay.", "Reserve a new pass", "Invoice expired"],
  Cancelled: ["Invoice cancelled", "Reserve a new pass to pay.", "Reserve a new pass", "Invoice cancelled"],
  Unknown: ["Pass not found", "Reserve a new pass for this workshop.", "Reserve a new pass", "Pass not found"],
};

function drawPass(code) {
  const canvas = el("pass-qr");
  canvas.hidden = true;
  canvas.width = 0;
  if (!code || !window.qrcode) return;
  try {
    const qr = window.qrcode(0, "M");
    qr.addData("fiber-doorlist:v1:" + code, "Byte");
    qr.make();
    const size = qr.getModuleCount();
    const quiet = 4;
    const unit = 12;
    canvas.width = canvas.height = (size + 2 * quiet) * unit;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#000";
    for (let row = 0; row < size; row++) {
      for (let col = 0; col < size; col++) {
        if (qr.isDark(row, col)) ctx.fillRect((col + quiet) * unit, (row + quiet) * unit, unit, unit);
      }
    }
    canvas.hidden = false;
  } catch {
    // The text code remains usable if canvas rendering is unavailable.
  }
}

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
  const code = status === "Paid" ? data.code : "";
  if (el("entry").value !== code) {
    drawPass(code);
    el("entry").value = code;
  }
  el("hint").hidden = status === "Paid";
  el("hint").textContent = data.admitted_at
    ? "Checked in at " + new Date(data.admitted_at).toLocaleTimeString("en-GB")
    : "Your code will appear after payment.";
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
    el("feedback").textContent = "No response yet. Checking your pass status.";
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
    el("feedback").textContent = field === "entry" ? "Code copied." : "Invoice copied.";
  } catch {
    input.focus();
    input.select();
    el("feedback").textContent = "Copy the selected text.";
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
