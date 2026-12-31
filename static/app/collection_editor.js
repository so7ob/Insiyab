// This screen has no rating form, vote store mutations or autosave.
(()=>{
 const items=new Map(boot.items.map(row=>[row.app.slug,row]));
 const index=new Map(apps.map(a=>[a.slug,a]));
 const grid=$('setGrid'),editor=$('modal');
 let selected,editing,keep,view,working=false;
 function render(){
  const q=$('setSearch').value.trim().toLowerCase();
  const slugs=[...new Set([...index.keys(),...items.keys()])];
  $('setCount').textContent=num(items.size)+' رمزًا محفوظًا';
  grid.innerHTML=slugs.map(slug=>{
   const current=items.get(slug),a=index.get(slug),name=a?.ar||E(current.app.ar);
   if(q&&![name,a?.en,a?.group,current?.app.ar].some(t=>t?.toLowerCase().includes(q)))return '';
   const neutral=a&&boot.previewSources[a.id];
   const src=(prefs.dark&&neutral?.dark)||neutral?.url||'/static/app/neutral.svg';
   const img=current?mark(current.choice,'',current):`<img class="set-muted" src="${E(src)}" alt="">`;
   return `<button data-slug="${E(slug)}" title="${current?'تعديل':'إضافة'} · ${name}" aria-label="${name} · ${current?'محفوظ':'إضافة رمز'}">
    ${img}<span>${name}</span></button>`
  }).join('')||'<p>لا توجد تطبيقات مطابقة.</p>';
  paint(grid);
 }
 function paintPreview(){
  $('setPreview').innerHTML=mark(editing,'',keep,view||keep?.view);
  if(boot.savedViews&&hasScene(editing,keep)){
   const adjust=document.createElement('button');adjust.type='button';adjust.textContent='ضبط الزاوية';
   adjust.onclick=()=>openScene(editing,keep,v=>{view=v;paintPreview()},view);
   $('setPreview').append(adjust)
  }
  paint($('setPreview'));
 }
 function colorsEditor(){
  $('setColors').innerHTML=editing.colors.map((hex,i)=>`<label>
   <input type="color" aria-label="اللون ${num(i+1)}" data-color="${i}" value="${hex}">
   <input aria-label="قيمة اللون ${num(i+1)}" data-hex="${i}" dir="ltr" value="${hex}" maxlength="7" required pattern="#[a-fA-F0-9]{6}"></label>`).join('');
  paintPreview()
 }
 function renderForm(){
  view=null;
  const a=index.get(selected),item=items.get(selected);
  $('modalTitle').textContent=a?.ar||item.app.ar;
  $('setCurrent').innerHTML=item?`<span>${mark(item.choice,'',item)} ${E(item.name)} · ${E(item.style)}${item.edition?' · إصدار '+num(item.edition):''}</span>`:'';
  $('setRemove').hidden=!item;
  $('setEditor').hidden=!a;
  $('setCommit').hidden=!a;
  $('setCustom').hidden=!keep;
  $('setOptions').hidden=!!keep;
  if(a){
   $('setStyles').innerHTML=visibleStyles.map(key=>`<option value="${key}" ${key===editing.style?'selected':''}>${styleNames[key]}</option>`).join('');
   if(!keep){
    const packed=a.artwork?.[editing.style];
    $('setIdeas').innerHTML=(packed?'<option value="0">أيقونة النمط</option>':'')+a.ideas.map((r,i)=>`<option value="${i+1}" ${editing.idea===i+1?'selected':''}>${r[0]}</option>`).join('');
    const i=editing.idea;
    $('setIcons').innerHTML=i===null?`<span>${designName(editing)}</span>`:a.ideas[i-1].slice(2).map(([label],v)=>{
     if(!styleAllows(a,editing.style,i,v)||v<firstVariant(a,editing.style,i))return '';
     const c=option(a.id,editing.style,i,v);
     return `<button type="button" aria-pressed="${v===editing.variant}" data-variant="${v}">${mark(c)}<small>${label}</small></button>`
    }).join('');
    $('setPalettes').innerHTML=['default',...keys(colors),'custom'].map(key=>`<option value="${key}" ${editing.palette===key?'selected':''}>${key==='default'?'ألوان النمط':key==='custom'?'تخصيص':colors[key][0]}</option>`).join('');
   }
   colorsEditor()
  }
  paint(editor)
 }
 grid.onclick=e=>{
  const b=e.target.closest('[data-slug]');
  if(!b)return;
  selected=b.dataset.slug;
  const a=index.get(selected);keep=items.get(selected);
  const link=$('copyIcon');if(link){link.hidden=!keep;link.href="/editor/?group="+link.dataset.group+"&app="+encodeURIComponent(selected)}
  editing=keep?copy(keep.choice):original(a.id,prefs.theme);
  $('setError').textContent='';
  renderForm();editor.showModal()
 };
 $('setChange').onclick=()=>{
  const a=index.get(selected);
  keep=null;editing=original(a.id,visibleStyles.includes(editing.style)?editing.style:prefs.theme);
  renderForm()
 };
 $('setStyles').onchange=e=>{editing=withStyle(editing,e.target.value,true);renderForm()};
 $('setIdeas').onchange=e=>{
  const i=+e.target.value;
  editing=!i?original(editing.appId,editing.style):option(editing.appId,editing.style,i,firstVariant(index.get(selected),editing.style,i));
  renderForm()
 };
 $('setIcons').onclick=e=>{
  const b=e.target.closest('[data-variant]');
  if(!b)return;
  editing=option(editing.appId,editing.style,editing.idea,+b.dataset.variant);renderForm()
 };
 $('setPalettes').onchange=e=>{
  if(e.target.value==='custom'){editing.palette='custom';$('setColors').querySelector('input').focus()}
  else{editing=withPalette(editing,e.target.value);colorsEditor()}
 };
 $('setColors').oninput=e=>{
  const field=e.target,i=+(field.dataset.color??field.dataset.hex),hex=field.value.toUpperCase();
  if(!/^#[A-F0-9]{6}$/.test(hex))return;
  editing.colors[i]=hex;editing.palette='custom';$('setPalettes').value='custom';
  for(const f of field.parentElement.querySelectorAll('input'))if(f!==field)f.value=hex;
  paintPreview()
 };
 async function save(remove){
  if(working)return;
  const exists=items.has(selected);
  if(remove&&!confirm('حذف هذا الرمز من المجموعة؟'))return;
  if(!remove&&exists&&!keep&&!confirm('استبدال الرمز المحفوظ لهذا التطبيق بالرمز المعروض؟'))return;
  working=true;
  editor.querySelector('fieldset').disabled=true;
  try{
   const payload=remove?{op:'remove',slug:selected}:keep?{op:'recolor',slug:selected,colors:editing.colors}:
      {op:'library',choice:editing,version:boot.id};
   const next=await collectionRequest({...payload,...(view&&!remove?{view}:{}),id:boot.group.id,revision:boot.group.revision});
   boot.group.revision=next.revision;
   if(remove)items.delete(selected);else items.set(selected,next.item);
   editor.close();render();notify(remove?'حُذف الرمز من المجموعة.':'حُفظ الرمز في المجموعة.')
  }catch(err){$('setError').textContent=err.message}
  finally{working=false;editor.querySelector('fieldset').disabled=false}
 }
 editor.oncancel=e=>{if(working)e.preventDefault()};
 $('setClose').onclick=()=>editor.close();
 $('setRemove').onclick=()=>save(true);
 $('setForm').onsubmit=e=>{e.preventDefault();save(false)};
 $('setSearch').oninput=render;
 grid.addEventListener('error',e=>{
  if(!e.target.dataset.artwork&&e.target.tagName==='IMG'&&!e.target.src.endsWith('/neutral.svg'))e.target.src='/static/app/neutral.svg'
 },true);
 new MutationObserver(()=>{prefs.dark=document.documentElement.dataset.mode==='dark';render()})
   .observe(document.documentElement,{attributes:true,attributeFilter:['data-mode']});
 window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
 render()
})();
