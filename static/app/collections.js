// Shared actions for account collections. No vote endpoint is used here.
async function collectionRequest(change){
 const response=await fetch(change?'/collections/save/':'/collections/?format=json',change?{
  method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value},
  body:JSON.stringify(change)
 }:{});
 if(response.redirected||response.status===403)throw Error('أعد تسجيل الدخول ثم حاول مرة أخرى.');
 if(response.status===404)throw Error('لم تعد المجموعة أو الجولة متاحة. أعد تحميل الصفحة.');
 const value=await response.json();
 if(!response.ok)throw Error(value.error||'تعذّر حفظ التعديلات.');
 return value
}

async function savePersonalPreview(){
 const items=eligibleApps.filter(a=>personalChoice(a.id)).map(a=>({
  app:a.id,revision:store.get(a.id).revision,
  field:isOpen&&explicitDrafts.get(a.id)===store.get(a.id).revision?'draft':'submitted'
 }));
 if(!items.length)return;
 try{
  const {groups}=await collectionRequest();
  if(!personalPreviewActive||route!=='home')return;
  show('saveSelection','حفظ كمجموعة',`<form id="saveSelection" class="saveSelection">
    <label>الرموز<select name="scope"><option value="">المعاينة كاملة (${num(items.length)})</option>
     ${items.map(i=>`<option value="${i.app}">${app(i.app)}${i.field==='draft'?' · مسودة':''}</option>`).join('')}</select></label>
    <label>حفظ في<select name="group"><option value="">مجموعة جديدة</option>
     ${groups.map(g=>`<option value="${g.id}">${E(g.name)}</option>`).join('')}</select></label>
    <label id="nameRow">اسم المجموعة<input name="title" required maxlength="70" autocomplete="off" placeholder="مثال · هوية المبيعات"></label>
    <p role="status" id="collectionChanges"></p>
    <p role="alert" id="setProblem"></p>
    <div class="dialogActions"><button class="primary" type="submit">حفظ المجموعة</button>
    <button class="ghost" type="button" data-do="close">رجوع</button></div>
   </form>`);
  const form=$('saveSelection'),fields=form.elements;
  const selected=()=>items.filter(i=>!fields.scope.value||i.app===+fields.scope.value);
  const target=()=>groups.find(g=>g.id===+fields.group.value);
  function report(){
   const group=target(),list=selected();
   $('nameRow').hidden=fields.title.disabled=!!group;
   const updated=list.filter(i=>group?.apps.includes(appData(i.app).slug));
   const drafts=list.filter(i=>i.field==='draft').length;
   $('collectionChanges').textContent=`إضافة ${num(list.length-updated.length)} · استبدال ${num(updated.length)}${drafts?' · من المسودات '+num(drafts):''}. تبقى الرموز الأخرى وأصواتك كما هي.`;
   if(updated.length)$('collectionChanges').textContent+=' سيتم استبدال '+updated.map(i=>app(i.app)).join('، ');
  }
  form.addEventListener('change',report);report();
  form.onsubmit=async e=>{
   e.preventDefault();
   const group=target(),submit=form.querySelector('[type=submit]');
   submit.disabled=true;
   try{
    const savedGroup=await collectionRequest({op:'round',round:boot.id,items:selected(),id:group?.id,revision:group?.revision,name:fields.title.value});
    if(dialog==='saveSelection')show('setSaved','حُفظت المجموعة',`<p>حُفظت الرموز في «${E(savedGroup.name)}».</p><div class="dialogActions"><a class="primary" href="/collections/${savedGroup.id}/">عرض المجموعة</a><button class="ghost" data-do="close">العودة</button></div>`);
   }catch(err){form.querySelector('[role=alert]').textContent=err.message;submit.disabled=false}
  }
 }catch(err){notify(err.message)}
}

(()=>{
 const dialog=document.getElementById('collectionForm');
 if(!dialog)return;
 const form=dialog.querySelector('form'),field=form.elements.name;
 let change;
 document.addEventListener('click',e=>{
  const b=e.target.closest('[data-collection]');
  if(!b)return;
  const op=b.dataset.collection,card=b.closest('[data-id]');
  if(op==='close'){dialog.close();return}
  change=card?{op,id:+card.dataset.id,revision:+card.dataset.revision}:{op};
  const name=card?.querySelector('h2').textContent||'';
  field.value=name;field.disabled=op==='delete';field.parentElement.hidden=field.disabled;
  document.getElementById('setTitle').textContent=op==='delete'?`حذف «${name}» وكل رموزها؟`:op==='create'?'مجموعة جديدة':'تعديل اسم المجموعة';
  form.querySelector('[type=submit]').textContent=op==='delete'?'تأكيد الحذف':'حفظ';
  form.querySelector('[role=alert]').textContent='';
  dialog.showModal();
  if(!field.disabled)field.focus()
 });
 form.onsubmit=async e=>{
  e.preventDefault();
  const submit=form.querySelector('[type=submit]');submit.disabled=true;
  try{
   const data=await collectionRequest({...change,name:field.value});
   location.href=change.op==='create'?'/collections/'+data.id+'/':'/collections/'
  }catch(err){form.querySelector('[role=alert]').textContent=err.message;submit.disabled=false}
 };
 window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
})();
