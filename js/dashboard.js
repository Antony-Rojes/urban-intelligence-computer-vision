/**
 * Top-level wiring: builds the left-rail task nav from /api/features,
 * tracks the currently selected video + feature, and dispatches an
 * analysis job when both are set.
 */
(function dashboard() {
  const state = {
    video: null, // { storedFilename, originalFilename }
    feature: null, // { id, name, description, categoryLabel }
  };

  function updateDispatchState() {
    const btn = document.getElementById("runTaskBtn");
    const hint = document.getElementById("taskHint");

    const ready = Boolean(state.video && state.feature);
    btn.disabled = !ready;

    if (ready) {
      hint.textContent = "Ready to dispatch.";
    } else if (!state.video && !state.feature) {
      hint.textContent = "Select a video and a task to enable this.";
    } else if (!state.video) {
      hint.textContent = "Upload a video to enable this.";
    } else {
      hint.textContent = "Select a task from the left to enable this.";
    }
  }

  const LIVE_FEATURE_ID = "live_face_recognition";

  function selectFeature(feature) {
    state.feature = feature;

    document.querySelectorAll(".feature-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.featureId === feature.id);
    });

    const isLive = feature.id === LIVE_FEATURE_ID;

    // Live Face Recognition bypasses the upload -> dispatch -> poll flow
    // entirely (see js/liveSearch.js), so swap the whole stage instead of
    // populating the task-summary panel.
    document.getElementById("uploadPanel").hidden = isLive;
    document.getElementById("taskPanel").hidden = isLive;
    document.getElementById("liveSearchPanel").hidden = !isLive;

    if (isLive) {
      document.getElementById("resultPanel").hidden = true;
      LiveSearchModule.activate();
      return;
    }

    LiveSearchModule.deactivate();

    document.getElementById("taskEmpty").hidden = true;
    document.getElementById("taskSelected").hidden = false;
    document.getElementById("taskCategoryLabel").textContent = feature.categoryLabel;
    document.getElementById("taskFeatureLabel").textContent = feature.name;
    document.getElementById("taskFeatureDescription").textContent = feature.description;

    updateDispatchState();
  }

  function buildNav(categories) {
    const list = document.getElementById("categoryList");
    const categoryTpl = document.getElementById("categoryTemplate");
    const featureTpl = document.getElementById("featureItemTemplate");

    list.innerHTML = "";

    categories.forEach((category, index) => {
      const node = categoryTpl.content.cloneNode(true);
      const group = node.querySelector(".category-group");
      const toggle = node.querySelector(".category-toggle");
      const featureList = node.querySelector(".feature-list");

      node.querySelector(".category-label").textContent = category.label;
      if (index === 0) group.classList.add("open");

      toggle.addEventListener("click", () => group.classList.toggle("open"));

      category.features.forEach((feature) => {
        const featureNode = featureTpl.content.cloneNode(true);
        const button = featureNode.querySelector(".feature-item");
        button.dataset.featureId = feature.id;
        featureNode.querySelector(".feature-name").textContent = feature.name;
        featureNode.querySelector(".feature-desc").textContent = feature.description;

        button.addEventListener("click", () =>
          selectFeature({
            id: feature.id,
            name: feature.name,
            description: feature.description,
            categoryLabel: category.label,
          })
        );

        featureList.appendChild(featureNode);
      });

      list.appendChild(node);
    });
  }

  async function loadHealth() {
    const pill = document.getElementById("systemStatus");
    const label = document.getElementById("systemStatusLabel");

    try {
      const health = await API.getHealth();
      document.getElementById("modelValue").textContent = health.gemini_model;
      document.getElementById("keysValue").textContent = health.gemini_keys_configured;

      if (health.gemini_keys_configured === 0) {
        pill.classList.add("offline");
        label.textContent = "No API keys configured";
      } else {
        pill.classList.remove("offline");
        label.textContent = "System online";
      }
    } catch (error) {
      pill.classList.add("offline");
      label.textContent = "Unreachable";
    }
  }

  async function dispatchTask() {
    const btn = document.getElementById("runTaskBtn");
    btn.disabled = true;
    btn.textContent = "Dispatching…";

    try {
      const { job } = await API.analyze(state.video.storedFilename, state.video.originalFilename, state.feature.id);
      JobsModule.renderJob(job);
      JobsModule.pollJob(job.id);
      HistoryModule.refresh();
    } catch (error) {
      const errorEl = document.getElementById("resultError");
      document.getElementById("resultPanel").hidden = false;
      document.getElementById("jobProgress").hidden = true;
      document.getElementById("resultBody").hidden = true;
      errorEl.hidden = false;
      errorEl.textContent = `Couldn't dispatch analysis: ${error.message}`;
    } finally {
      btn.textContent = "Dispatch analysis";
      updateDispatchState();
    }
  }

  async function init() {
    loadHealth();

    LiveSearchModule.init();
    JobsModule.init(() => HistoryModule.refresh());
    HistoryModule.init((job) => {
      if (job.status === "completed" || job.status === "failed") {
        JobsModule.renderJob(job);
      } else {
        JobsModule.pollJob(job.id);
      }
    });

    UploadModule.init((video) => {
      state.video = video;
      updateDispatchState();
    });

    document.getElementById("runTaskBtn").addEventListener("click", dispatchTask);

    try {
      const { categories } = await API.getFeatures();
      buildNav(categories);
    } catch (error) {
      document.getElementById("categoryList").innerHTML =
        `<div class="task-empty">Couldn't load task list: ${error.message}</div>`;
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
