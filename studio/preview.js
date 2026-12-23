// The links also open real MP4 files when JavaScript or <dialog> is unavailable.
const preview = document.querySelector("#preview");
if (typeof preview?.showModal === "function") {
  const player = preview.querySelector("video");
  const direct = preview.querySelector("a");
  for (const link of document.querySelectorAll("a[data-caption]")) {
    link.addEventListener("click", event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
      event.preventDefault();
      preview.querySelector("h2").textContent = link.dataset.title;
      preview.querySelector("p").textContent = link.dataset.caption;
      player.poster = link.href.replace(/\.mp4$/, ".webp");
      direct.href = player.src = link.href;
      preview.showModal();
      // Native controls remain usable if the device requires a second tap.
      player.play().catch(() => {});
    });
  }
  preview.querySelector("button").addEventListener("click", () => preview.close());
  preview.addEventListener("click", event => {
    if (event.target === preview) preview.close();
  });
  preview.addEventListener("close", () => {
    player.pause();
    player.removeAttribute("src");
    player.removeAttribute("poster");
    player.load();
  });
}
