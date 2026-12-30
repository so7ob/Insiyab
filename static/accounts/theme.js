(() => {
  let mode;
  try { mode = localStorage.getItem("insiyab-mode"); } catch {}
  if (mode !== "dark" && mode !== "light") {
    mode = "light";
  }
  document.documentElement.dataset.mode = mode;
})();
