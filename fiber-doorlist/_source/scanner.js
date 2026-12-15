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
    const camera = add("button", "Scan QR");
    const photo = add("button", "Choose photo");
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
      camera.textContent = "Scan QR";
      camera.disabled = photo.disabled = disabled || !available;
      file.value = "";
      hint.textContent = available ? "" : "Scanner unavailable. Enter the code manually.";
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
      if (!match) return onError("This QR code isn’t a Fiber Doorlist pass. Check the guest’s ticket.");
      onCode(match[1]);
    }

    function inspect(id) {
      if (id !== version) return;
      let result;
      try {
        if (video.readyState >= 2) result = decode(video, video.videoWidth, video.videoHeight, 840);
      } catch {
        return fail("Couldn’t read the camera image. Choose a photo or enter the code.");
      }
      if (result) return finish(result);
      timer = setTimeout(() => inspect(id), 160);
    }

    camera.onclick = async () => {
      if (disabled || !available) return;
      if (!video.hidden) return stop();
      if (!navigator.mediaDevices?.getUserMedia) {
        return fail("Camera access requires HTTPS or localhost. Choose a photo or enter the code.");
      }
      stop();
      const id = version;
      camera.textContent = "Stop camera";
      photo.disabled = true;
      video.hidden = false;
      hint.textContent = "Allow camera access to scan the pass.";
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
          if (id === version) fail("Camera disconnected. Restart it or enter the code.");
        };
        await video.play();
      } catch {
        if (id === version) fail("Camera unavailable. Check permissions, choose a photo or enter the code.");
        return;
      }
      if (id !== version) return;
      hint.textContent = "Point the camera at the QR code. Check-in starts automatically.";
      inspect(id);
    };

    photo.onclick = () => file.click();
    file.onchange = async () => {
      const image = file.files[0];
      if (!image || disabled || !available) return;
      stop();
      if (!["image/jpeg", "image/png", "image/webp"].includes(image.type) || image.size > 12 * 1024 * 1024) {
        return fail("Choose a JPG, PNG or WebP image up to 12 MB.");
      }
      const id = version;
      camera.disabled = photo.disabled = true;
      hint.textContent = "Looking for a QR code…";
      let bitmap, result;
      try {
        bitmap = await createImageBitmap(image);
        if (id !== version) return;
        result = decode(bitmap, bitmap.width, bitmap.height, 1600);
      } catch {
        if (id === version) fail("Couldn’t open the photo. Try another image or enter the code.");
        return;
      } finally {
        bitmap?.close();
      }
      if (!result) return fail("No QR code found. Try a closer photo or enter the code.");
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
