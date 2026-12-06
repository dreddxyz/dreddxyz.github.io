const art = document.querySelector(".sculpture");
const motion = matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
let frame = 0;
function resetArt() {
  cancelAnimationFrame(frame);
  art.style.removeProperty("--rx");
  art.style.removeProperty("--ry");
}
art.addEventListener("pointermove", event => {
  if (!motion.matches) return;
  const bounds = art.getBoundingClientRect();
  const x = (event.clientX - bounds.left) / bounds.width - 0.5;
  const y = (event.clientY - bounds.top) / bounds.height - 0.5;
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(() => {
    art.style.setProperty("--rx", (-y * 8).toFixed(2) + "deg");
    art.style.setProperty("--ry", (x * 10).toFixed(2) + "deg");
  });
});
art.addEventListener("pointerleave", resetArt);
motion.addEventListener("change", resetArt);
