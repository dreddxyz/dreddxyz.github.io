const guest = document.getElementById("guest-action");
const check = document.getElementById("check");
const code = document.getElementById("code");
const reset = document.getElementById("reset");
const passStatus = document.getElementById("pass-status");
let state = "new";
let admittedAt;

function desk(title, detail, outcome = "") {
  document.querySelector(".desk").dataset.state = outcome;
  document.getElementById("decision").textContent = title;
  document.getElementById("detail").textContent = detail;
}

guest.addEventListener("click", () => {
  if (state === "new") {
    state = "open";
    passStatus.textContent = "Sample invoice open · 1 test CKB";
    guest.textContent = "Simulate payment";
    check.disabled = false;
    reset.hidden = false;
    desk("Ready to check", "Try checking before and after payment.");
  } else if (state === "open") {
    state = "paid";
    passStatus.textContent = "Paid in preview. Present this code at the door.";
    code.textContent = "DEMO-" + crypto.randomUUID().slice(0, 8).toUpperCase();
    code.hidden = false;
    guest.hidden = true;
    desk("Ready to check", "Check the code on this guest pass.");
  }
});

check.addEventListener("click", () => {
  if (state === "open") {
    desk("Awaiting payment", "This invoice is still open. The guest cannot enter.", "unpaid");
  } else if (state === "paid") {
    admittedAt = new Date().toLocaleTimeString();
    state = "used";
    passStatus.textContent = "Checked in at " + admittedAt + ".";
    desk("Entry granted", "Admitted at " + admittedAt + ". Try the same pass again.", "ok");
  } else if (state === "used") {
    desk("Already checked in", "First admitted at " + admittedAt + ". A second entry is blocked.", "used");
  }
});

reset.addEventListener("click", () => window.location.reload());
