(() => {
  for (const group of document.querySelectorAll("[data-participation]")) {
    const apps = group.hasAttribute("data-apps");
    const controls = [...group.querySelectorAll('input[type=checkbox]')];
    const count = group.querySelector("[data-style-count]");
    const update = () => {
      const n = controls.filter(c=>c.checked).length;
      count.textContent = n ? (apps ? "التطبيقات المختارة " : "الأنماط المختارة ") + n + " من " + controls.length : apps ? "اختر تطبيقًا واحدًا على الأقل" : "اختر نمطًا واحدًا على الأقل";
      count.classList.toggle("error", !n);
      controls[0]?.setCustomValidity(n ? "" : count.textContent);
    };
    group.addEventListener("change",update);
    group.querySelectorAll("[data-all]").forEach(button=>button.addEventListener("click",()=>{
      for(const box of controls) box.checked=button.dataset.all==="yes";
      update();
    }));
    update();
    window.addEventListener("pageshow",update);
  }
})();
