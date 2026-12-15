// Runs before the app so the page never flashes the wrong theme.
// A saved choice ("light" or "dark") wins; otherwise the CSS follows the system setting.
(function () {
  var root = document.documentElement;
  try {
    var saved = localStorage.getItem("theme");
    if (saved === "light" || saved === "dark") root.setAttribute("data-theme", saved);
  } catch (e) {
    /* Storage can be blocked; the system setting still applies. */
  }
  // Sections on the welcome page start hidden and reveal on scroll only when the browser can do it.
  if ("IntersectionObserver" in window) root.classList.add("can-reveal");
})();
