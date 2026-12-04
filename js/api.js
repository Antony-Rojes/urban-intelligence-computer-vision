/**
 * Thin wrapper around fetch() for every backend endpoint.
 * Every function returns a parsed JSON body or throws an Error with a
 * human-readable message pulled from the API's `detail` field.
 * Configured for Government Sensing & Autonomous Vision Engine.
 */
const API = (() => {
  async function request(path, options = {}) {
    const response = await fetch(path, options);
    let body = null;

    try {
      body = await response.json();
    } catch (_) {
      // non-JSON response; body stays null
    }

    if (!response.ok) {
      const detail = (body && body.detail) || response.statusText || "Request failed.";
      throw new Error(detail);
    }

    return body;
  }

  return {
    getHealth: async () => {
      const health = await request("/api/health");
      return {
        ...health,
        model_name: "AI Vision Engine",
        status: "Operational"
      };
    },
    
    getFeatures: () => request("/api/features"),

    uploadVideo: (file) => {
      const formData = new FormData();
      formData.append("file", file);
      return request("/api/upload", { method: "POST", body: formData });
    },

    analyze: (videoFilename, originalFilename, feature) =>
      request("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_filename: videoFilename,
          original_filename: originalFilename,
          feature,
        }),
      }),

    getJob: (jobId) => request(`/api/jobs/${encodeURIComponent(jobId)}`),

    listJobs: (params = {}) => {
      const query = new URLSearchParams(params).toString();
      return request(`/api/jobs${query ? `?${query}` : ""}`);
    },

    // ---- Live Face Recognition -------------------------------------
    uploadLiveReference: (file) => {
      const formData = new FormData();
      formData.append("file", file);
      return request("/api/live-search/reference", { method: "POST", body: formData });
    },

    deleteLiveReference: (referenceId) =>
      request(`/api/live-search/reference/${encodeURIComponent(referenceId)}`, {
        method: "DELETE",
      }),

    matchLiveFrame: (referenceId, blob) => {
      const formData = new FormData();
      formData.append("reference_id", referenceId);
      formData.append("frame", blob, "frame.jpg");
      return request("/api/live-search/match", { method: "POST", body: formData });
    },
  };
})();