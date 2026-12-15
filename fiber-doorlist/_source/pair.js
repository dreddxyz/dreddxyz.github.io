"use strict";
function qr(text, alt) {
  const symbol = qrcode(0, "M");
  symbol.addData(text, "Byte");
  symbol.make();
  const image = new Image();
  image.src = symbol.createDataURL(7, 28);
  image.alt = alt;
  return image;
}
async function pair() {
  const {desks, passes} = await (await fetch("/links", {headers: {"X-Pair": "local"}})).json();
  const local = desks.A.startsWith("http://127.0.0.1:");
  const section = document.querySelector("#pairs");
  document.querySelector("#instructions").textContent =
    (passes.length ? "Practice · 20 passes, no payments. " : "Pudge · Check paid passes. ") +
    (local ? "Open both desks on this computer. To use phones, start the server with HTTPS. " :
      "Connect each phone to the venue network, then scan its desk QR code with the phone’s camera. ") +
    "Links expire when the server stops. Keep them private.";
  for (const [name, url] of Object.entries(desks)) {
    const link = document.createElement("a");
    link.target = "_blank";
    link.rel = "noreferrer noopener";
    link.href = url;
    if (!local) link.append(qr(url, "Pair Desk " + name));
    link.append("Open Desk " + name + " ↗");
    section.append(link);
  }
  if (!passes.length) return;
  document.querySelector("#practice").hidden = false;
  document.querySelector("#hide").onclick = e => {
    section.hidden = !section.hidden;
    e.target.textContent = section.hidden ? "Show desk links" : "Hide desk links";
  };
  passes.forEach((code, index) => {
    const card = document.createElement("article");
    const title = "Guest " + (index + 1);
    const value = document.createElement("code");
    value.textContent = code;
    card.append(title, qr("fiber-doorlist:v1:" + code, title), value);
    document.querySelector("#passes").append(card);
  });
}
pair().catch(() => document.querySelector("#instructions").textContent = "Check that the server is running, then refresh this page.");
