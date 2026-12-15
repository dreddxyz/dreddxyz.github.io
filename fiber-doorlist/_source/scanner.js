"use strict";

window.DoorScanner = {
  mount({root, onCode, onError}) {
    const add = (tag, text) => {
      const node = document.createElement(tag);
      if (text) node.textContent = text;
      root.append(node);
      return node;
    };
    root.classList.add("door-scanner");
    const camera = add("button", "Сканировать QR");
    const photo = add("button", "Выбрать фото");
    camera.type = photo.type = "button";
    const file = add("input");
    file.type = "file";
    file.accept = "image/png,image/jpeg,image/webp";
    file.hidden = true;
    const video = add("video");
    video.playsInline = video.muted = video.hidden = true;
    const hint = add("p");
    hint.setAttribute("role", "status");
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d", {willReadFrequently: true});
    const available = !!(ctx && window.jsQR);
    let version = 0;
    let timer;
    let disabled = false;

    function stop() {
      version++;
      clearTimeout(timer);
      video.srcObject?.getTracks().forEach(track => track.stop());
      video.srcObject = null;
      video.hidden = true;
      canvas.width = 0;
      camera.textContent = "Сканировать QR";
      camera.disabled = photo.disabled = disabled || !available;
      file.value = "";
      hint.textContent = available ? "" : "Сканер недоступен. Введите код вручную.";
    }

    function fail(message) {
      stop();
      onError(message);
    }

    function decode(source, width, height, maxEdge) {
      if (!width || !height) return null;
      const scale = Math.min(1, maxEdge / Math.max(width, height));
      canvas.width = Math.max(1, Math.round(width * scale));
      canvas.height = Math.max(1, Math.round(height * scale));
      ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
      const frame = ctx.getImageData(0, 0, canvas.width, canvas.height);
      return window.jsQR(frame.data, frame.width, frame.height, {inversionAttempts: "dontInvert"});
    }

    function finish(qr) {
      stop();
      const match = /^fiber-doorlist:v1:([a-zA-Z0-9_-]{32})$/.exec(qr.data);
      if (!match) return onError("Это не QR-код билета Fiber Doorlist. Проверьте билет гостя.");
      onCode(match[1]);
    }

    function inspect(id) {
      if (id !== version) return;
      let result;
      try {
        if (video.readyState >= 2) result = decode(video, video.videoWidth, video.videoHeight, 840);
      } catch {
        return fail("Не удалось прочитать кадр. Выберите фото или введите код.");
      }
      if (result) return finish(result);
      timer = setTimeout(() => inspect(id), 160);
    }

    camera.onclick = async () => {
      if (disabled || !available) return;
      if (!video.hidden) return stop();
      if (!navigator.mediaDevices?.getUserMedia) {
        return fail("Для камеры нужен HTTPS или localhost. Можно выбрать фото или ввести код.");
      }
      stop();
      const id = version;
      camera.textContent = "Остановить камеру";
      photo.disabled = true;
      video.hidden = false;
      hint.textContent = "Разрешите доступ к камере для проверки билета.";
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: false, video: {facingMode: {ideal: "environment"}, width: {ideal: 1280}},
        });
        if (id !== version) {
          stream.getTracks().forEach(track => track.stop());
          return;
        }
        video.srcObject = stream;
        stream.getVideoTracks()[0].onended = () => {
          if (id === version) fail("Камера отключена. Запустите её снова или введите код.");
        };
        await video.play();
      } catch {
        if (id === version) fail("Камера недоступна. Проверьте разрешение, выберите фото или введите код.");
        return;
      }
      if (id !== version) return;
      hint.textContent = "Наведите камеру на QR-код. Проверка начнётся автоматически.";
      inspect(id);
    };

    photo.onclick = () => file.click();
    file.onchange = async () => {
      const image = file.files[0];
      if (!image || disabled || !available) return;
      stop();
      if (!["image/jpeg", "image/png", "image/webp"].includes(image.type) || image.size > 12 * 1024 * 1024) {
        return fail("Выберите JPG, PNG или WebP до 12 МБ.");
      }
      const id = version;
      camera.disabled = photo.disabled = true;
      hint.textContent = "Ищем QR-код на фото…";
      let bitmap, result;
      try {
        bitmap = await createImageBitmap(image);
        if (id !== version) return;
        result = decode(bitmap, bitmap.width, bitmap.height, 1600);
      } catch {
        if (id === version) fail("Не удалось открыть фото. Попробуйте другое или введите код.");
        return;
      } finally {
        bitmap?.close();
      }
      if (!result) return fail("QR-код не найден. Выберите фото крупнее или введите код.");
      finish(result);
    };

    window.addEventListener("pagehide", stop);
    document.addEventListener("visibilitychange", () => {
      if (document.hidden && !video.hidden) stop();
    });
    stop();
    return {stop, setDisabled(value) {
      disabled = value;
      stop();
    }};
  },
};
