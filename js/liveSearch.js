/**
 * Live Face Recognition (Missing Person & Person-of-Interest Search):
 * Upload a reference photo, then scan a live camera feed in real time for a facial match.
 */
const LiveSearchModule = (() => {
  const CAPTURE_INTERVAL_MS = 2500;
  const JPEG_QUALITY = 0.85;

  let referenceId = null;
  let stream = null;
  let captureTimer = null;
  let requestInFlight = false;

  function el(id) {
    return document.getElementById(id);
  }

  function resetBanner() {
    const banner = el("liveMatchBanner");
    if (!banner) return;
    banner.hidden = true;
    banner.classList.remove("match", "no-match");
    banner.textContent = "";
  }

  function setHint(text) {
    const hint = el("liveHint");
    if (hint) hint.textContent = text;
  }

  function logEvent(text, isMatch) {
    const log = el("liveLog");
    if (!log) return;
    const row = document.createElement("div");
    row.className = "live-log-row" + (isMatch ? " is-match" : "");
    const time = new Date().toLocaleTimeString();
    row.innerHTML = `<span class="mono live-log-time">${time}</span><span>${text}</span>`;
    log.prepend(row);
    while (log.children.length > 25) {
      log.removeChild(log.lastChild);
    }
  }

  async function handleReferenceFile(file) {
    if (!file) return;

    const btn = el("liveRefSelectBtn");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Uploading Photo…";
    }

    try {
      const result = await API.uploadLiveReference(file);
      referenceId = result.reference_id;

      const thumb = el("liveRefThumb");
      const name = el("liveRefName");
      const sel = el("liveRefSelected");
      const startBtn = el("liveStartBtn");

      if (thumb) thumb.src = URL.createObjectURL(file);
      if (name) name.textContent = file.name;
      if (sel) sel.hidden = false;
      if (startBtn) startBtn.disabled = false;

      setHint("Ready. Open live camera access to start facial match scanning.");
    } catch (error) {
      alert(`Couldn't upload reference photo: ${error.message}`);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = "Choose Photo";
      }
    }
  }

  function clearReference() {
    stopCamera();
    const oldId = referenceId;
    referenceId = null;

    const input = el("liveRefInput");
    const sel = el("liveRefSelected");
    const startBtn = el("liveStartBtn");

    if (input) input.value = "";
    if (sel) sel.hidden = true;
    if (startBtn) startBtn.disabled = true;

    setHint("Upload a reference photo to enable live camera scanning.");
    resetBanner();

    if (oldId) {
      API.deleteLiveReference(oldId).catch(() => {});
    }
  }

  async function startCamera() {
    if (!referenceId) return;

    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user" },
        audio: false,
      });
    } catch (error) {
      alert(
        `Couldn't access live camera: ${error.message}. ` +
          `Please check browser camera permissions.`
      );
      return;
    }

    const video = el("liveVideo");
    if (video) {
      video.srcObject = stream;
      await video.play();
    }

    const startBtn = el("liveStartBtn");
    const stopBtn = el("liveStopBtn");
    const indicator = el("liveScanningIndicator");

    if (startBtn) startBtn.hidden = true;
    if (stopBtn) stopBtn.hidden = false;
    if (indicator) indicator.hidden = false;

    setHint("Scanning live camera feed for facial match…");
    logEvent("Live camera access granted. Facial recognition active.", false);

    captureTimer = setInterval(captureAndMatch, CAPTURE_INTERVAL_MS);
  }

  function stopCamera() {
    if (captureTimer) {
      clearInterval(captureTimer);
      captureTimer = null;
    }
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      stream = null;
    }

    const video = el("liveVideo");
    if (video) video.srcObject = null;

    const startBtn = el("liveStartBtn");
    const stopBtn = el("liveStopBtn");
    const indicator = el("liveScanningIndicator");

    if (startBtn) startBtn.hidden = false;
    if (stopBtn) stopBtn.hidden = true;
    if (indicator) indicator.hidden = true;

    resetBanner();
    if (referenceId) setHint("Ready. Open live camera access to start scanning.");
  }

  function captureFrameBlob() {
    const video = el("liveVideo");
    if (!video || !video.videoWidth) return Promise.resolve(null);

    const canvas = el("liveCanvas");
    if (!canvas) return Promise.resolve(null);

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);

    return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", JPEG_QUALITY));
  }

  async function captureAndMatch() {
    if (requestInFlight || !referenceId || !stream) return;

    const blob = await captureFrameBlob();
    if (!blob) return;

    requestInFlight = true;
    const indicator = el("liveScanningIndicator");
    if (indicator) indicator.textContent = "Scanning…";

    try {
      const result = await API.matchLiveFrame(referenceId, blob);
      renderMatchResult(result);
    } catch (error) {
      logEvent(`Frame analysis failed: ${error.message}`, false);
    } finally {
      requestInFlight = false;
    }
  }

  function renderMatchResult(result) {
    const banner = el("liveMatchBanner");
    if (!banner) return;
    const pct = result.confidence != null ? Math.round(result.confidence * 100) : null;

    banner.hidden = false;
    if (result.match_found) {
      banner.classList.add("match");
      banner.classList.remove("no-match");
      banner.textContent = pct != null ? `TARGET MATCH DETECTED — ${pct}% Confidence` : "TARGET MATCH DETECTED";
      logEvent(
        pct != null ? `Match alert confirmed (${pct}% confidence).` : "Match alert confirmed.",
        true
      );
    } else {
      banner.classList.add("no-match");
      banner.classList.remove("match");
      banner.textContent = "No match detected — scanning continuous feed…";
      logEvent("Frame clear — scanning continuous feed.", false);
    }
  }

  function activate() {
    const panel = el("liveSearchPanel");
    if (panel) panel.hidden = false;
  }

  function deactivate() {
    const panel = el("liveSearchPanel");
    if (panel) panel.hidden = true;
    stopCamera();
  }

  function init() {
    const dropzone = el("liveRefDropzone");
    const input = el("liveRefInput");
    const selectBtn = el("liveRefSelectBtn");
    const clearBtn = el("liveRefClearBtn");
    const startBtn = el("liveStartBtn");
    const stopBtn = el("liveStopBtn");

    if (selectBtn && input) {
      selectBtn.addEventListener("click", () => input.click());
      input.addEventListener("change", () => handleReferenceFile(input.files[0]));
    }

    if (clearBtn) clearBtn.addEventListener("click", clearReference);
    if (startBtn) startBtn.addEventListener("click", startCamera);
    if (stopBtn) stopBtn.addEventListener("click", stopCamera);

    if (dropzone) {
      ["dragenter", "dragover"].forEach((evt) =>
        dropzone.addEventListener(evt, (e) => {
          e.preventDefault();
          dropzone.classList.add("drag-over");
        })
      );
      ["dragleave", "drop"].forEach((evt) =>
        dropzone.addEventListener(evt, (e) => {
          e.preventDefault();
          dropzone.classList.remove("drag-over");
        })
      );
      dropzone.addEventListener("drop", (e) => {
        const file = e.dataTransfer.files && e.dataTransfer.files[0];
        handleReferenceFile(file);
      });
    }
  }

  return { init, activate, deactivate };
})();