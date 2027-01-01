(() => {
 const form=document.getElementById('packForm'),result=document.getElementById('packResult');
 const apply=document.getElementById('packApply'),samples=document.getElementById('packSamples');
 // Use a local fragment for the return cell. Never navigate to an arbitrary URL.
 const back=document.getElementById('packBack');
 if(back){
  if(location.hash.startsWith('#cell=')){
   back.hash=location.hash;
   for(const link of document.querySelectorAll('.pack-items ~ nav a,.st-tabs a[href^="?pack="]'))link.hash=location.hash
  }
  return
 }
 const archive=form.elements.archive;
 let preview='',pending=false;
 const reset=()=>{archive.removeAttribute('aria-invalid');preview='';apply.hidden=true;samples.replaceChildren();result.textContent=''};
 form.addEventListener('input',reset);
 form.addEventListener('submit',async e=>{
  e.preventDefault();
  if(pending)return;
  const op=e.submitter?.value||'preview',data=new FormData(form);
  data.set('operation',op);data.set('preview',preview);
  reset();pending=true;form.inert=true;result.textContent='جارٍ التحقق من الملفات…';
  try{
   const response=await fetch(form.action,{method:'POST',body:data});
   const body=await response.json();
   if(!response.ok){
    result.textContent=body.error;
    if(body.field==='archive')archive.setAttribute('aria-invalid','true');
    if(response.status===409){
     const reload=document.createElement('a');reload.href=location.pathname;reload.textContent=' تحديث الحزم';result.append(reload)
    }
    return
   }
   if(body.applied){location.href=location.pathname;return}
   const changes=Object.entries(body.editions).map(([key,n])=>key+' ('+n+')');
   result.textContent=[body.slug,body.revision,'٥ أفكار و٢٠ رمزًا لكل نمط',
      changes.length?'تحديث '+changes.join('، '):'الإصدار مطابق'].join(' · ');
   for(const sample of body.samples){
    const item=document.createElement('figure'),caption=document.createElement('figcaption');
    const image=new Image();image.src=sample.src;image.alt=sample.name;caption.textContent=sample.name;
    item.append(image,caption);samples.append(item)
   }
   preview=body.preview;apply.hidden=!changes.length
  }catch{result.textContent='تعذّر التحقق. راجع حجم الحزمة والاتصال وصلاحية الجلسة.'}
  finally{pending=false;form.inert=false;if(archive.hasAttribute('aria-invalid'))archive.focus()}
 });
 const search=document.getElementById('packSearch'),missing=document.getElementById('packMissing');
 const rows=[...document.querySelectorAll('[data-pack-app]')];
 const clean=s=>s.normalize('NFKD').toLowerCase().replace(/[\u0640\u064b-\u065f]/g,'').trim();
 function filter(){
  const q=clean(search.value);
  let count=0;
  for(const row of rows){
   row.hidden=!clean(row.dataset.packApp).includes(q)||(missing.checked&&!row.querySelector('[data-missing]'));
   if(!row.hidden)count++
  }
  document.getElementById('packCount').textContent=count+' من '+rows.length+' تطبيقًا'
 }
 search.oninput=missing.onchange=filter;
 document.getElementById('allPacks').onclick=()=>{search.value='';missing.checked=false;filter();search.focus()};
 const state=new URLSearchParams(location.hash.slice(1));
 const cell=document.getElementById(state.get('cell'));
 if(cell?.matches('.pack-matrix a')){
  search.value=state.get('q')||'';missing.checked=state.get('missing')==='1';
 }
 filter();
 if(cell?.matches('.pack-matrix a'))cell.focus();
 document.querySelector('.pack-matrix').addEventListener('click',e=>{
  const link=e.target.closest('a');if(!link)return;
  const hash=new URLSearchParams({cell:link.id,q:search.value,missing:missing.checked?'1':'0'});
  link.hash=hash;history.replaceState(null,'','#'+hash)
 });
})();
