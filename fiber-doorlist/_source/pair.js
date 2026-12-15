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
    (passes.length ? "Тренировка · 20 билетов без платежей. " : "Pudge · Проверка оплаченных билетов. ") +
    (local ? "Откройте стойки на этом компьютере. Для телефонов запустите режим HTTPS. " :
      "Каждый волонтёр открывает свой QR-код камерой телефона в сети мероприятия. ") +
    "Доступ действует до остановки сервера. Не показывайте ссылки гостям.";
  for (const [name, url] of Object.entries(desks)) {
    const link = document.createElement("a");
    link.target = "_blank";
    link.rel = "noreferrer noopener";
    link.href = url;
    if (!local) link.append(qr(url, "Подключить стойку " + name));
    link.append("Открыть стойку " + name + " ↗");
    section.append(link);
  }
  if (!passes.length) return;
  document.querySelector("#practice").hidden = false;
  document.querySelector("#hide").onclick = e => {
    section.hidden = !section.hidden;
    e.target.textContent = section.hidden ? "Показать доступ к стойкам" : "Скрыть доступ к стойкам";
  };
  passes.forEach((code, index) => {
    const card = document.createElement("article");
    const title = "Гость " + (index + 1);
    const value = document.createElement("code");
    value.textContent = code;
    card.append(title, qr("fiber-doorlist:v1:" + code, title), value);
    document.querySelector("#passes").append(card);
  });
}
pair().catch(() => document.querySelector("#instructions").textContent = "Проверьте, запущен ли сервер, и обновите страницу.");
