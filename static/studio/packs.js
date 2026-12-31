(() => {
 const form=document.getElementById('packForm'),result=document.getElementById('packResult');
 const apply=document.getElementById('packApply'),samples=document.getElementById('packSamples');
 let preview='',pending=false;
 const reset=()=>{preview='';apply.hidden=true;samples.replaceChildren();result.textContent=''};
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
   if(!response.ok){result.textContent=body.error;return}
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
  finally{pending=false;form.inert=false}
 });
 document.getElementById('packSearch').addEventListener('input',e=>{
  const q=e.target.value.trim().toLowerCase();
  for(const row of document.querySelectorAll('[data-pack-app]'))row.hidden=!row.dataset.packApp.toLowerCase().includes(q)
 })
})();
