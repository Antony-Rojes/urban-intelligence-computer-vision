/**
 * Hub landing page initialization for Government Command Officers.
 */
(function hub() {
  const splash = document.getElementById("splashScreen");
  if (!splash) return;

  let dismissed = false;

  function dismiss() {
    if (dismissed) return;
    dismissed = true;
    splash.classList.add("splash-skip");
    splash.setAttribute("aria-hidden", "true");
    window.setTimeout(() => splash.remove(), 400);
  }

  splash.addEventListener("click", dismiss);
  window.addEventListener("keydown", dismiss, { once: true });
  window.setTimeout(dismiss, 2200);
})();