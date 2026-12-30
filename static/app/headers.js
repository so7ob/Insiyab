(() => {
  const trigger = document.getElementById('mobileMenuButton');
  const drawer = document.getElementById('sectionMenu');
  const links = document.querySelector('[data-section-links]');
  if (!links || !trigger || !drawer?.showModal) return;
  const slot = document.createComment('section navigation');
  links.before(slot);
  const narrow = matchMedia('(max-width: 960px)');
  function layout() {
    if (drawer.open) drawer.close();
    trigger.hidden = !narrow.matches;
    if (narrow.matches) drawer.querySelector('[data-menu-panel]').append(links);
    else slot.after(links);
  }
  trigger.addEventListener('click', () => {
    drawer.showModal();
    trigger.setAttribute('aria-expanded', 'true');
  });
  drawer.addEventListener('close', () => trigger.setAttribute('aria-expanded', 'false'));
  drawer.addEventListener('click', event => {
    // Close the drawer before a command opens the normal application dialog.
    const rect = drawer.getBoundingClientRect();
    if (event.target.closest('a,button') || (event.target === drawer &&
        (event.clientX < rect.left || event.clientX > rect.right ||
         event.clientY < rect.top || event.clientY > rect.bottom))) drawer.close();
  });
  narrow.addEventListener('change', layout);
  layout();
})();

document.addEventListener('submit',event=>{
  if(!event.target.matches('form[action^="/accounts/logout/"]'))return;
  try{
    for(const key of Object.keys(sessionStorage)){
      if(key.startsWith('insiyab-preview:'))sessionStorage.removeItem(key)
    }
  }catch{}
});
