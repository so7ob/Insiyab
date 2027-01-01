(() => {
  const panel = document.getElementById('sidebar');
  if (!panel) return;
  const opener = document.getElementById('mobileMenuButton');
  const drawer = document.getElementById('sectionMenu');
  const toggle = document.getElementById('sideToggle');
  const mobile = matchMedia('(max-width: 1199px)');
  const root = document.documentElement;
  const toolbar = document.querySelector('.page-toolbar');
  const measure = () => root.style.setProperty('--shell-top', toolbar.offsetHeight + 'px');
  new ResizeObserver(measure).observe(toolbar);
  measure();
  const key = 'insiyab-sidebar';
  const editor = document.body.classList.contains('editor-page');
  let compact = editor;
  if (!editor) {
    try { compact = localStorage.getItem(key) === 'compact'; } catch {}
  }

  function updateWidth() {
    const folded = !mobile.matches && compact;
    root.classList.toggle('side-compact', folded);
    toggle.setAttribute('aria-expanded', String(!folded));
    toggle.title = folded ? 'توسيع القائمة' : 'طي القائمة';
    toggle.setAttribute('aria-label', toggle.title);
  }
  function showCurrent() {
    const nav = panel.querySelector('nav'), active = nav.querySelector('[aria-current=page]');
    if (!active) return;
    const offset = active.getBoundingClientRect().bottom - nav.getBoundingClientRect().bottom;
    if (offset > 0) nav.scrollTop += offset + 4;
  }
  function layout() {
    if (drawer.open) drawer.close();
    const overlay = mobile.matches && !!drawer.showModal;
    opener.hidden = !overlay;
    if (overlay) drawer.append(panel);
    else drawer.before(panel);
    updateWidth();
    if (!overlay) showCurrent();
  }
  toggle.addEventListener('click', () => {
    compact = !compact;
    updateWidth();
    if (editor) return; // Expanding the editor sidebar affects only this visit.
    try { localStorage.setItem(key, compact ? 'compact' : 'expanded'); } catch {}
  });
  opener.addEventListener('click', () => {
    drawer.showModal();
    opener.setAttribute('aria-expanded', 'true');
    drawer.querySelector('[data-close-menu]').focus({preventScroll: true});
    showCurrent();
  });
  drawer.addEventListener('close', () => opener.setAttribute('aria-expanded', 'false'));
  drawer.addEventListener('click', event => {
    if (event.target === drawer || event.target.closest('a,[data-close-menu],#signout button')) drawer.close();
  });
  mobile.addEventListener('change', layout);
  layout();

  // The launcher also redraws artwork and persists its theme in controller.js.
  if (!document.body.classList.contains('launcher-page')) {
    const mode = document.getElementById('modeBtn');
    const describe = () => {
      const dark = root.dataset.mode === 'dark';
      if (document.body.classList.contains('editor-page')) root.classList.toggle('dark', dark);
      mode.title = dark ? 'التبديل إلى الوضع الفاتح' : 'التبديل إلى الوضع الداكن';
      mode.setAttribute('aria-label', mode.title);
      mode.setAttribute('aria-pressed', String(dark));
    };
    mode.addEventListener('click', () => {
      root.dataset.mode = root.dataset.mode === 'dark' ? 'light' : 'dark';
      describe();
      try { localStorage.setItem('insiyab-mode', root.dataset.mode); } catch {}
    });
    describe();
  }
})();

document.addEventListener('submit',event=>{
  if(event.defaultPrevented || !event.target.matches('form[action^="/accounts/logout/"]'))return;
  try{
    for(const key of Object.keys(sessionStorage)){
      if(key.startsWith('insiyab-preview:'))sessionStorage.removeItem(key)
    }
  }catch{}
});
