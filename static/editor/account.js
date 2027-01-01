// Only display preferences live in browser storage. Documents are account-scoped.
let current={},raster='',pending=null,lastFailure=null,writing=null;
const timelines=new Map(),contexts={},personal=new Map();
const token=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
async function post(data){
 const res=await fetch('/editor/api/',{method:'POST',headers:{'Content-Type':'application/json',
  'X-CSRFToken':Q('[name=csrfmiddlewaretoken]').value},body:JSON.stringify(data)});
 const value=await res.json().catch(()=>({error:'تحقّق من الاتصال وجلسة الحساب'}));
 if(!res.ok||value.error)throw Object.assign(Error(value.error||'تعذّر الحفظ'),{status:res.status});
 return value
}
function mark(saved){
 const el=$('autosave');
 el.classList.toggle('pending',!saved);
 el.dataset.failed=String(!saved&&!!lastFailure);
 const failure=lastFailure?.status===409?'تعارض النسخة · مراجعة الخيارات':'تعذّر الحفظ · إعادة المحاولة';
 const label=!saved?(lastFailure?failure:'جارٍ حفظ المسودة…'):
  !current.id?'المصدر · لم يبدأ التحرير':current.saved?
   (current.draftChanged?'حُفظت المسودة · آخر إصدار مسمّى · ':'حُفظ الإصدار المسمّى · ')+current.saved:'حُفظت المسودة الخاصة';
 el.innerHTML=icon(saved?'CircleCheck':'CircleDashed')+esc(label)
}
function snapshot(){
 const doc={schema:'insiyab.icon/1',selected:String(selected)};
 if(mode3)doc.model=structuredClone(model);
 else{
  const markup=raster?art.innerHTML.replaceAll(raster,"urn:insiyab:raster"):art.innerHTML;
  doc.svg=`<svg xmlns="${ns}" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 512 512" width="512" height="512">${markup}</svg>`
 }
 return doc
}
async function transfer(payload,at){
 pending={payload,at};lastFailure=null;mark(false);
 try{
  const result=await post(payload);
  Object.assign(current,result);docId=result.id;
  if(result.name){docTitle=result.name;renderTop()}
  dirty=at!==committed;pending=null;mark(!dirty);return true
 }catch(e){
  dirty=true;lastFailure=e;mark(false);
  if(e.status&&(e.status<500||payload.op!=='draft'))pending=null;
  if($('nameWarn')&&modal.open)$('nameWarn').textContent=e.message;
  else if(e.status===409)conflict();
  else toast(e.message+' · اختر إعادة المحاولة');
  return false
 }
}
function payload(op){
 return {op,token:token(),revision:current.revision,project:current.id,
  source:current.id?undefined:current.source,document:snapshot()}
}
async function persist(){
 clearTimeout(savetime);
 if(writing)return writing;
 if(!dirty)return true;
 writing=(async()=>{
  while(dirty){
   const job=pending||{payload:payload('draft'),at:committed};
   if(!await transfer(job.payload,job.at))return false
  }
  return true
 })();
 try{return await writing}finally{writing=null}
}
async function saveVersion(name,revision=false){
 if(writing&&!await writing)return;
 if(pending&&!await persist())return;
 clearTimeout(savetime);
 const fork=!revision&&(current.name||lastFailure?.status===409);
 const group=groupData(current.source.app);
 if(group===false)return;
 const params={...group,...payload(fork?'fork':'save'),name,note:$('note')?.value||''};
 writing=transfer(params,committed);
 try{
  if(!await writing)return;
  modal.close();toast('حُفظت المراجعة في «رموزي»')
 }finally{writing=null;if(dirty&&!lastFailure)persist()}
}
function conflict(){
 pop('تعارض الحفظ',`<p>${esc(lastFailure?.message)}. يمكنك فتح المستند الأحدث أو حفظ تعديلاتك باسم مختلف.</p><div class="modactions">${B('reloadLatest','فتح الأحدث')+B('save','حفظ باسم','Save','prime')}</div>`,'small')
}
function targetVector(a){
 const icons=db[a]?.icons||{};
 const s=!mode3&&icons[style]?style:icons.v1?'v1':Object.keys(icons).find(k=>k!=='naht');
 return activeVector[a]||{s:s||'naht',v:'n'}
}
function timelineKey(){return current.id?'p'+current.id:[current.source?.artworkId,style,slot].join(':')}
async function enter(a,st,sl,cp=null,userSvg='',discard=false,filename=''){
 if(busy)return false;
 if(committed&&state()!==committed)changed();
 if(!discard&&((dirty||writing)&&!await persist()))return false;
 if(!st){const t=targetVector(a);st=t.s;sl=t.v}
 busy=true;hidePop();$('busy').hidden=false;clearTimeout(savetime);
 try{
  const locator=userSvg?{scope:'import',svg:userSvg,filename}:cp?.group?{scope:'collection',group:cp.group,app:a}:{...boot.scope,app:a,style:st,slot:sl};
  const data=await post(cp?.id?{op:'open',project:cp.id,number:cp.number}:{op:'load',source:locator});
  const src=data.source;
  if(committed&&!discard){
   timelines.set(timelineKey(),{revision:current.revision,historyBack,historyNext,zoom,dx,dy,selected});
   if(timelines.size>8)timelines.delete(timelines.keys().next().value);
   contexts[Number(mode3)]={a:app,st:style,sl:slot,cp:current.id?{id:current.id}:null,userSvg:customSVG,filename:current.source.filename}
  }
  modal.close();pane();clearMany();multiMode=false;rememberNode=null;glassMode='all';nodeSub='move';
  drag=null;stopNodes();engine?.destroy();engine=null;$('solidStage').replaceChildren();
  current=data;docId=data.id||'';docTitle=data.name||src.filename?.replace(/\.svg$/i,'')||'';app=src.app||a||keys[0];style=src.style;slot=src.slot;
  mode3=src.format==='glb';customSVG=src.scope==='import'?data.content:'';
  raster=src.format==='raster'?data.content:'';pack={ideas:db[app]?.ideas||[],labels:{}};
  if(!mode3&&!customSVG)activeVector[app]={s:style,v:slot,url:src.url};
  tool='pointer';tab=mode3?'scene':'props';stopIndex=0;gradientKey='';manualSnap=null;committed='';dirty=false;pending=lastFailure=null;
  const old=timelines.get(timelineKey()),prior=!discard&&!cp?.number&&old?.revision===data.revision?old:{};
  ({zoom=1,dx=0,dy=0,historyBack=[],historyNext=[],selected=''}=prior);
  prop.scrollTop=0;$('solidStage').hidden=!mode3;$('flatStage').hidden=mode3;
  sel.replaceChildren();art.replaceChildren();resizeScene();
  source=mode3?src.url:raster?rasterSource():data.content;
  const doc=data.document;
  if(mode3){
   if(!db[app])db[app]={n:src.name,icons:{},thumb:src.url};
   db[app].cam=src.origin;
   const bytes=Uint8Array.from(atob(data.content),c=>c.charCodeAt(0));
   initModel(bytes,doc?.model);selected=Number(prior.selected??doc?.selected??0)
  }else{
   salesSource=null;if(isSale())cache.sales={styles:{'v1/n':source}};
   initVector();baseline=artURL();
   if(doc){
    const root=new DOMParser().parseFromString(raster?doc.svg.replaceAll("urn:insiyab:raster",raster):doc.svg,'image/svg+xml').documentElement;
    for(const n of A('image',root))n.setAttribute('href',raster);
    art.replaceChildren(...Array.from(root.children));
    selected=prior.selected||doc.selected;resolveSelected();syncLinks()
   }
  }
  committed=state();busy=false;renderTop();refresh();mark(true);$('layers').scrollTop=0;
  if(cp?.number){dirty=true;mark(false);await persist()}
  return true
 }catch(e){
  if(!committed)pop('تعذّر فتح الرمز',`<p>${esc(e.message)}</p>${B('library','اختيار رسم آخر')+B('file','فتح SVG')}`);
  else toast(e.message);
  return false
 }finally{busy=false;$('busy').hidden=true}
}
function switchMode(id){
 const t=contexts[id];
 return t?enter(t.a,t.st,t.sl,t.cp,t.userSvg,false,t.filename):id?enter(app,'naht','n'):enter(app)
}
async function variant(a=app,v=style){
 if(!db[a])return library();
 let images;
 try{images=(await post({op:'options',source:{...boot.scope,app:a}})).images}
 catch(e){toast(e.message);return}
 const available=Object.keys(styles).filter(k=>Object.keys(images).some(id=>id.startsWith(k+'/')));
 if(!available.includes(v))v=available[0];
 const card=(id,title,cl='opt')=>images[v+'/'+id]?`<button data-go="load:${esc(a)}:${esc(v)}:${id}" class="${cl} ${id===slot&&a===app&&v===style?'on':''}"><img loading="lazy" alt="" src="${esc(images[v+'/'+id])}"><span>${esc(title)}</span></button>`:'';
 const sections=db[a].ideas.map((t,i)=>{
  const cards=t.s.map((label,j)=>card((i+1)+'-'+j,label)).join('');
  return cards?`<h3 class="idea"><span class="counter">${i+1}</span>${esc(t.n)}</h3><div class="catalog four">${cards}</div>`:''
 }).join('');
 pop(db[a].n+' · اختر رسمًا',`<div class="styleList">${available.map(k=>B('variant:'+a+':'+k,styles[k],'',v===k?'on':'')).join('')}</div>
 <div class="mb spread"><span>${esc(styles[v])}</span>${B('filter:'+(v==='naht'?3:2),'كل التطبيقات','LayoutGrid','txt')}</div>
 ${card('n','أيقونة النمط','native wide')}${sections||'<p>لا تتوفر بدائل مستقلة في هذا الإصدار.</p>'}`,'large')
}
async function libraryMine(){
 if(dirty&&!await persist())return;
 try{
  const {items}=await post({op:'list'});personal.clear();
  const html=items.map(it=>{
   personal.set(it.id,it);
   const action=(key,title)=>B(key+':'+it.id,title,'','outlined');
   return `<article class="project">${it.preview?`<img src="${esc(it.preview)}" alt="" loading="lazy">`:''}<div>
    <h3>${esc(it.name||'مسودة · '+it.label)}</h3>
    <small>${it.style==='import'?'ملف مستورد · '+esc(it.label):esc(it.label+' · '+(styles[it.style]||'SVG')+' · '+it.slot)}
    · مشروع ${it.id} · <time datetime="${esc(it.modified)}">${new Date(it.modified).toLocaleString('ar')}</time>
    ${it.saved?(it.draftChanged?' · مسودة معدّلة بعد مراجعة ':' · مراجعة ')+it.saved:''}</small>
    <div class="actions">${it.archived?action('restore','إلغاء الأرشفة'):action('project','متابعة')+(it.saved?action('revert','استعادة المحفوظ')+action('renameProject','تسمية')+(it.app?action('collect','إضافة إلى مجموعة'):'')+action('proposal','تقديم للمراجعة')+action('archive','أرشفة'):'')}</div></div></article>`
  }).join('');
  pop('رموزي',html||'ستجد هنا مسوداتك ونسخك الخاصة بعد أول تعديل.')
 }catch(e){toast(e.message)}
}
async function manageProject(op,it){
 const data={op,project:it.id,revision:it.revision,token:token()};
 if(op==='rename'){data.name=prompt('اسم المشروع',it.name);if(!data.name)return}
 if(op==='archive'&&!confirm('أرشفة هذه النسخة؟'))return;
 try{
  const saved=await post(data);
  if(docId===it.id){
   if(op==='archive'){await enter(app,style,slot,null,customSVG,true)}
   else{Object.assign(current,saved);docTitle=saved.name;renderTop()}
  }
  await libraryMine()
 }catch(e){pop('تعذّر التعديل',esc(e.message)+B('mine','رموزي'))}
}
// All editor exits (sidebar, profile, file menu and sign-out) share the same save gate.
let leaving=false;
async function beforeLeave(){
 if(leaving)return false;
 leaving=true;
 try{
  if(committed&&!busy&&state()!==committed)changed();
  if(!dirty&&!writing)return true;
  if(lastFailure?.status===409){conflict();return false}
  if(await persist()&&!dirty)return true;
  if(!modal.open)$('autosave').focus();
  return false
 }finally{leaving=false}
}
$('sidebar').addEventListener('click',event=>{
 const link=event.target.closest('a');
 if(!link||event.defaultPrevented||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
 event.preventDefault();
 if(link.dataset.view==='editor'){
  if($('sectionMenu').open)$('sectionMenu').close();
  $('docStyle').focus();
  return
 }
 leave(link.href)
});
$('signout').addEventListener('submit',async event=>{
 if(!writing&&!dirty&&!leaving&&(!committed||busy||state()===committed))return;
 event.preventDefault();
 if(await beforeLeave())$('signout').requestSubmit()
});
async function leave(url){
 if(!await beforeLeave())return;
 if(url)location.assign(url);
 else if(document.referrer.startsWith(location.origin+'/')&&history.length>1)history.back();
 else location.assign(boot.scope.round?'/?round='+boot.scope.round:'/')
}
function accountAction(k,x){
 const it=personal.get(+x);
 switch(k){
 case 'brush':case 'erase':case 'mask':case 'cleanMask':rasterAction(k);break;
 case 'accountViews':myViews();break;
 case 'proposal':propose(it);break;
 case 'submitReview':sendReview(it);break;
 case 'collect':groupPicker(it);break;
 case 'toGroup':toGroup(it);break;
 case 'review':leave('/editor/review/');break;
 case 'account':pop('خيارات الملف والعودة',`<div class="actions">${B('return','عودة')+B('home','التطبيقات')+B('profile','حسابي')+B('collections','مجموعاتي')+B('mine','رموزي')+B('review','مراجعات الرموز')+B('help','الدليل')}${current.name?B('version','حفظ مراجعة','Save','prime'):''}</div>`,'small');break;
 case 'home':leave($('sidebar').querySelector('[data-view=home]').href);break;
 case 'profile':leave(boot.profile);break;
 case 'collections':leave('/collections/');break;
 case 'return':leave();break;
 case 'status':if(lastFailure?.status===409)conflict();else if(dirty)persist();else handle('account');break;
 case 'version':saveVersion(current.name,true);break;
 case 'reloadLatest':enter(app,style,slot,docId?{id:docId}:null,customSVG,true);break;
 case 'project':enter(it.app,it.style,it.slot,it);break;
 case 'revert':if(confirm('استعادة آخر مراجعة محفوظة بدل المسودة الحالية؟'))enter(it.app,it.style,it.slot,{...it,number:it.saved});break;
 case 'archive':case 'restore':case 'renameProject':manageProject(k==='renameProject'?'rename':k,it);break;
 default:return false
 }
 return true
}
window.addEventListener('beforeunload',e=>{if(dirty||writing){e.preventDefault();e.returnValue=true}});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&dirty)persist()});
function rasterSource(){
 return `<svg xmlns="${ns}" viewBox="0 0 448 448"><image data-raster="1" width="448" height="448" href="${raster}"/></svg>`
}
async function myViews(op='list',params={}){
 const src=current.source;
 if(!mode3||!boot.views)return;
 const locator=current.id?{editor:true,project:current.id}:{editor:src};
 try{
  const result=await Naht.request(locator,op,params);
  if(current.source!==src)return;
  const rows=result.views;
  const card=(v,i)=>`<article class="project"><div><strong>${v.favorite?'★ ':''}${esc(v.name)}</strong>
   <bdi>${v.view.azimuthDeg}° · ${v.view.elevationDeg}° · ×${v.view.zoom}</bdi>
   <div class="actions">${[['restore','استدعاء'],['update','تحديث'],['name','تسمية'],['fav','المفضّل'],['delete','حذف']].map(([k,t])=>`<button data-view-action="${k}" data-i="${i}">${t}</button>`).join('')}</div></div></article>`;
  pop('ضبط الزاوية · زواياي',`<div class="saveHead"><div class="frame"><img src="${engine.snapshot()}" alt=""></div>
   <bdi>${fmt(model.camera.az)}° · ${fmt(model.camera.el)}° · ×${fmt(model.camera.zoom)}</bdi></div>
   <div class="actions"><button data-view-action="new" class="prime">حفظ في زواياي</button>${B('close','مواصلة الضبط')}</div>${rows.map(card).join('')}`);
  for(const b of A('[data-view-action]',$('content')))b.onclick=()=>{
   const k=b.dataset.viewAction,v=rows[+b.dataset.i],id=v?.id;
   if(k==='restore'){model.camera=Naht.camera(v.view);modal.close();renderModel();refresh();changed();return}
   if(k==='delete'){if(confirm('حذف هذا المنظر؟'))myViews('delete',{id});return}
   if(k==='fav')return myViews('save',{id,favorite:!v.favorite});
   if(k==='update')return myViews('save',{id,view:Naht.from(model.camera)});
   const name=prompt('اسم المنظر',v?.name||'');
   if(name)myViews('save',{id,name,view:v?.view||Naht.from(model.camera)})
  }
 }catch(e){pop('زواياي',esc(e.message))}
}

async function fillGroups(select){
 try{
  const response=await fetch('/collections/?format=json');
  const {groups}=await response.json();
  for(const item of groups){
   const option=new Option(item.name,item.id);
   option.group=item;select.add(option)
  }
  if(!groups.length)select.options[0].text='أنشئ مجموعة من صفحة مجموعاتي'
 }catch{select.disabled=true;toast('تعذّر تحميل المجموعات')}
}
function groupData(slug){
 const option=$('saveGroup')?.selectedOptions[0],g=option?.group;
 if(!g)return {};
 const replace=g.apps.includes(slug);
 if(replace&&!confirm('استبدال رمز هذا التطبيق في مجموعة «'+g.name+'»؟'))return false;
 return {group:g.id,groupRevision:g.revision,replace}
}
function groupPicker(it){
 pop('إضافة مراجعة إلى مجموعة',`<label>${esc(it.name)} · ${it.saved}<select class="entry" id="saveGroup"><option value="">اختر مجموعة</option></select></label>
 <p id="nameWarn"></p><div class="actions">${B('toGroup:'+it.id,'إضافة النسخة','Check','prime')+B('collections','مجموعاتي')}</div>`,'small');
 fillGroups($('saveGroup'))
}
async function toGroup(it){
 const data=groupData(it.app);if(!data?.group)return;
 try{await post({op:'collect',version:it.version,...data});modal.close();toast('حُفظت لقطة مستقلة في المجموعة')}
 catch(e){$('nameWarn').textContent=e.message}
}
function propose(it){
 const choices=items=>Object.entries(items).map(([k,v])=>`<option value="${esc(k)}">${esc(v)}</option>`).join('');
 const key=it.style==='nuqtaDark'?'nuqta':it.style;
 pop('تقديم مراجعة ثابتة',`<h3>${esc(it.name)} · مراجعة ${it.saved}</h3>
 <label>التطبيق<select class="entry" id="targetApp">${choices(Object.fromEntries(keys.map(k=>[k,db[k].n])))}</select></label>
 <label>النمط<select class="entry" id="targetStyle">${choices(Object.fromEntries(Object.entries(styles).filter(([k])=>!['nuqtaDark','raff'].includes(k))))}</select></label>
 <label>الفكرة<select class="entry" id="targetIdea"></select></label>
 <label><input type="checkbox" id="rights"> أملك حق مشاركة هذه المراجعة ونشر عنوانها ورسمها في المكتبة.</label>
 <p class="tiny">يشاهد المراجع الرسم وملاحظة المراجعة. لا تُرسل التعديلات اللاحقة تلقائيًا.</p>
 <p id="nameWarn" role="alert"></p><div class="actions">${B('submitReview:'+it.id,'تقديم المراجعة','Check','prime')+B('close','إلغاء')}</div>`,'small');
 if(it.app){$('targetApp').value=it.app;$('targetApp').disabled=true;$('targetStyle').value=key;$('targetStyle').disabled=true}
 const ideas=()=>{$('targetIdea').innerHTML=(db[$('targetApp').value]?.ideas||[]).map((r,i)=>`<option value="${i+1}">${esc(r.n)}</option>`).join('')};
 $('targetApp').onchange=ideas;ideas();
 if(it.slot.includes('-'))$('targetIdea').value=it.slot.split('-')[0]
}
async function sendReview(it){
 if(!$('rights').checked){$('nameWarn').textContent='تحقق من حق النشر أولًا';return}
 try{
  const result=await post({op:'submit',version:it.version,style:$('targetStyle').value,app:$('targetApp').value,idea:Number($('targetIdea').value),rights:true});
  const titles={pending:result.created?'قُدّمت المراجعة':'الطلب بانتظار المراجعة',
   change:'طُلب تعديل هذه النسخة',reject:'رُفضت هذه المراجعة',accept:'قُبلت في مسودة النمط'};
  if(result.version!==it.version||!result.id||!Object.hasOwn(titles,result.status))throw Error('تحقّق من حالة الطلب في مراجعات الرموز');
  const edit=result.status==='change'?'<p>عدّل المشروع ثم احفظ مراجعة جديدة قبل إعادة التقديم.</p>'+B('project:'+it.id,'فتح للتعديل'):'';
  pop(titles[result.status],'<p>طلب '+result.id+' · مراجعة '+result.number+'</p>'+edit+B('review','متابعة القرار')+B('close','إغلاق'),'small')
 }catch(e){$('nameWarn').textContent=e.message}
}
