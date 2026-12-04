/**
 * Renders the right-rail "event log" from /api/jobs, and lets clicking a
 * past job reload its result into the main result panel (read-only replay).
 */
const HistoryModule = (() => {
  let onSelectJob = () => {};

  function relativeTime(isoString) {
    const then = new Date(isoString + (isoString.endsWith("Z") ? "" : "Z"));
    const diffSeconds = Math.round((Date.now() - then.getTime()) / 1000);

    if (diffSeconds < 60) return "just now";
    if (diffSeconds < 3600) return `${Math.floor(diffSeconds / 60)}m ago`;
    if (diffSeconds < 86400) return `${Math.floor(diffSeconds / 3600)}h ago`;
    return `${Math.floor(diffSeconds / 86400)}d ago`;
  }

  async function refresh() {
    const feed = document.getElementById("eventFeed");

    try {
      const { jobs } = await API.listJobs({ limit: 40 });

      if (!jobs.length) {
        feed.innerHTML = '<div class="event-empty">No analyses yet this session.</div>';
        return;
      }

      feed.innerHTML = "";
      const template = document.getElementById("eventItemTemplate");

      jobs.forEach((job) => {
        const node = template.content.cloneNode(true);
        const button = node.querySelector(".event-item");
        node.querySelector(".event-status-dot").classList.add(job.status);
        node.querySelector(".event-feature").textContent = job.feature;
        node.querySelector(".event-video").textContent = job.original_filename;
        node.querySelector(".event-time").textContent = relativeTime(job.created_at);
        button.addEventListener("click", () => onSelectJob(job));
        feed.appendChild(node);
      });
    } catch (error) {
      feed.innerHTML = `<div class="event-empty">Couldn't load history: ${error.message}</div>`;
    }
  }

  function init(selectCallback) {
    onSelectJob = selectCallback || (() => {});
    document.getElementById("refreshHistoryBtn").addEventListener("click", refresh);
    refresh();
  }

  return { init, refresh };
})();
