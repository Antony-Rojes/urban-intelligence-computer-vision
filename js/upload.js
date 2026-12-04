/**
 * Handles the video dropzone: file selection, drag & drop, and uploading
 * to /api/upload as soon as a file is chosen. Notifies the dashboard via
 * the `onUploaded` callback once a video is stored on the server.
 */
const UploadModule = (() => {
  let onUploaded = () => {};

  function formatSize(mb) {
    return mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.round(mb * 1024)} KB`;
  }

  function setBusy(isBusy) {
    const btn = document.getElementById("selectVideoBtn");
    btn.disabled = isBusy;
    btn.textContent = isBusy ? "Uploading…" : "Choose file";
  }

  async function handleFile(file) {
    if (!file) return;

    setBusy(true);

    try {
      const result = await API.uploadVideo(file);

      document.getElementById("selectedFile").hidden = false;
      document.getElementById("selectedFileName").textContent = result.original_filename;
      document.getElementById("selectedFileSize").textContent = formatSize(result.file_size_mb);

      onUploaded({
        storedFilename: result.stored_filename,
        originalFilename: result.original_filename,
      });
    } catch (error) {
      alert(`Upload failed: ${error.message}`);
    } finally {
      setBusy(false);
    }
  }

  function init(callback) {
    onUploaded = callback;

    const dropzone = document.getElementById("dropzone");
    const input = document.getElementById("videoInput");

    document.getElementById("selectVideoBtn").addEventListener("click", () => input.click());
    input.addEventListener("change", () => handleFile(input.files[0]));

    document.getElementById("clearVideoBtn").addEventListener("click", () => {
      input.value = "";
      document.getElementById("selectedFile").hidden = true;
      onUploaded(null);
    });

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
      handleFile(file);
    });
  }

  return { init };
})();
