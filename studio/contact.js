const copyEmail = document.querySelector(".email-actions button");
const address = document.getElementById("email-address");
const feedback = document.querySelector("#contact [role=status]");
const defaultLabel = feedback.textContent;
let resetFeedback;

copyEmail.hidden = false;
copyEmail.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(address.textContent);
    feedback.textContent = copyEmail.dataset.copied;
  } catch {
    // Keep the address easy to copy even when clipboard access is denied.
    window.getSelection()?.selectAllChildren(address);
    feedback.textContent = copyEmail.dataset.manual;
  }
  clearTimeout(resetFeedback);
  feedback.classList.add("has-feedback");
  resetFeedback = setTimeout(() => {
    feedback.textContent = defaultLabel;
    feedback.classList.remove("has-feedback");
  }, 3500);
});
