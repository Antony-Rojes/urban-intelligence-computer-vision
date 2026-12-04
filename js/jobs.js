/**
 * Polls /api/jobs/{id} until a job leaves the queued/processing states,
 * and renders whatever state it's in (progress, result, or error) into
 * the result panel.
 * Government Sensing & Autonomous AI Vision Analytics Platform.
 */
const JobsModule = (() => {
  const POLL_INTERVAL_MS = 1800;
  let pollTimer = null;
  let onSettled = () => {};

  const STAGE_LABEL = {
    queued: "Queued for Processing",
    processing: "Analyzing Video Feed Frames…",
    completed: "Analysis Complete",
    failed: "Analysis Failed",
  };

  function els() {
    return {
      panel: document.getElementById("resultPanel"),
      subtitle: document.getElementById("resultSubtitle"),
      progress: document.getElementById("jobProgress"),
      fill: document.getElementById("progressFill"),
      label: document.getElementById("progressLabel"),
      body: document.getElementById("resultBody"),
      error: document.getElementById("resultError"),
    };
  }

  function showProgress(job) {
    const { panel, subtitle, progress, fill, label, body, error } = els();
    if (!panel) return;

    panel.hidden = false;
    if (subtitle) subtitle.textContent = `Feature: ${job.feature} · Video: ${job.original_filename}`;
    if (progress) progress.hidden = false;
    if (body) body.hidden = true;
    if (error) error.hidden = true;

    if (label) label.textContent = STAGE_LABEL[job.status] || job.status;

    if (fill) {
      if (job.status === "queued") {
        fill.classList.remove("indeterminate");
        fill.style.width = "15%";
      } else {
        fill.classList.add("indeterminate");
      }
    }
  }

  function detectionBadgeClass(feature, detected) {
    if (!detected) return "clear";
    const highSeverity = ["live_face_recognition", "anpr", "vehicle_tracking"];
    return highSeverity.includes(feature) ? "critical" : "detected";
  }

  function renderCompleted(job) {
    const { panel, subtitle, progress, body, error } = els();
    if (!panel) return;

    panel.hidden = false;
    if (subtitle) subtitle.textContent = `Feature: ${job.feature} · Video: ${job.original_filename}`;
    if (progress) progress.hidden = true;
    if (error) error.hidden = true;
    if (body) body.hidden = false;

    const result = job.result || {};
    const analysis = result.analysis || {};

    const badge = document.getElementById("detectionBadge");
    if (badge) {
      badge.className = `detection-badge ${detectionBadgeClass(job.feature, job.detected)}`;
      badge.textContent = job.detected ? "Condition / Target Detected" : "Clear (No anomaly detected)";
    }

    const confEl = document.getElementById("confidenceReadout");
    if (confEl) {
      confEl.textContent = job.confidence != null ? `Confidence Score: ${(job.confidence * 100).toFixed(0)}%` : "Confidence: N/A";
    }

    const sumEl = document.getElementById("resultSummary");
    if (sumEl) {
      sumEl.textContent = analysis.summary || analysis.description || "No official summary generated.";
    }

    const descEl = document.getElementById("resultDescription");
    if (descEl) {
      descEl.textContent = analysis.description || "—";
    }

    const rawBlock = document.getElementById("rawJsonBlock");
    if (rawBlock) {
      rawBlock.textContent = JSON.stringify(analysis, null, 2);
    }

    const frameGrid = document.getElementById("frameGrid");
    if (frameGrid) {
      frameGrid.innerHTML = "";
      (job.frame_manifest || []).forEach((frame) => {
        const img = document.createElement("img");
        img.src = frame.frame_url;
        img.alt = `Evidence frame ${frame.frame_number} at ${frame.timestamp_seconds}s`;
        img.loading = "lazy";
        frameGrid.appendChild(img);
      });
    }

    const metaList = document.getElementById("metaList");
    if (metaList) {
      metaList.innerHTML = "";
      const metaPairs = [
        ["AI Model", "AI Vision Engine"],
        ["Duration", job.video_duration_seconds != null ? `${job.video_duration_seconds}s` : "—"],
        ["Frames Analyzed", job.frames_analyzed ?? "—"],
        ["Job Tracking ID", job.id],
      ];
      metaPairs.forEach(([label, value]) => {
        const dt = document.createElement("dt");
        dt.textContent = label;
        const dd = document.createElement("dd");
        dd.textContent = value;
        metaList.appendChild(dt);
        metaList.appendChild(dd);
      });
    }
  }

  function renderFailed(job) {
    const { panel, subtitle, progress, body, error } = els();
    if (!panel) return;
    panel.hidden = false;
    if (subtitle) subtitle.textContent = `Feature: ${job.feature} · Video: ${job.original_filename}`;
    if (progress) progress.hidden = true;
    if (body) body.hidden = true;
    if (error) {
      error.hidden = false;
      error.textContent = job.error || "Analysis failed for an unknown reason.";
    }
  }

  function renderJob(job) {
    if (job.status === "completed") {
      renderCompleted(job);
    } else if (job.status === "failed") {
      renderFailed(job);
    } else {
      showProgress(job);
    }
  }

  function stopPolling() {
    if (pollTimer) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }
  }

  async function pollJob(jobId) {
    stopPolling();

    const tick = async () => {
      try {
        const { job } = await API.getJob(jobId);
        renderJob(job);

        if (job.status === "completed" || job.status === "failed") {
          onSettled(job);
          return;
        }

        pollTimer = setTimeout(tick, POLL_INTERVAL_MS);
      } catch (error) {
        const { error: errorEl, progress, body } = els();
        if (progress) progress.hidden = true;
        if (body) body.hidden = true;
        if (errorEl) {
          errorEl.hidden = false;
          errorEl.textContent = `Lost track of analysis job: ${error.message}`;
        }
      }
    };

    await tick();
  }

  function init(settledCallback) {
    onSettled = settledCallback || (() => {});
  }

  return { init, pollJob, renderJob, stopPolling };
})();