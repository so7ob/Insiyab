const $=id=>document.getElementById(id),query=(q,root=document)=>[...root.querySelectorAll(q)],main=$('main'),modal=$('modal'),keys=Object.keys;
const E=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=n=>String(n).replace(/[0-9]/g,a=>'٠١٢٣٤٥٦٧٨٩'[a]);
const fields=keys(dims),POS=14,app=n=>appData(n)?.ar||'تطبيق '+num(n),copy=x=>JSON.parse(JSON.stringify(x));
const uid=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
const stamp=()=>new Date().toISOString(),fmt=d=>new Date(d).toLocaleDateString('ar',{day:'numeric',month:'short',year:'numeric'});
let keepCustom=false,alternativeLook;

const boot=JSON.parse($('boot').textContent),{apps,oldOrder,styles:families,palettes:allColors}=boot.catalog;
const presetOrder=['ember','mint','ocean','formal','plum','orchid','berry','sand'];
const colors=Object.fromEntries([...new Set([...presetOrder,...keys(allColors)])].filter(k=>k in allColors).map(k=>[k,allColors[k]]));
const styleOrder=['odoo','classic','nuqta','raff','tadakhul','v1','v3','naht'];
const visibleStyles=[...styleOrder,...keys(families).filter(k=>!styleOrder.includes(k))].filter(k=>families[k]?.enabled);
const styles=Object.fromEntries(visibleStyles.map(k=>[k,[E(families[k].name),E(families[k].description)]]));
const engine=s=>families[s].engine;
for(const a of apps){
 {
  a.full=a.full||a.ar;
  for(const field of ['ar','full','group'])a[field]=E(a[field]);
 }
 for(const row of a.ideas){
  row[0]=E(row[0]);row[1]=E(row[1]);for(const item of row.slice(2))item[0]=E(item[0]);
 }
 for(const slot of Object.values(a.native))slot[2]=E(slot[2]);
}
for(const pal of Object.values(colors))pal[0]=E(pal[0]);
const isOpen=boot.status==='open',locked=boot.status==='closed',runoff=keys(boot.shortlist).length>0;
const eligibleApps=apps.filter(a=>!runoff||boot.shortlist[a.id]),totalApps=eligibleApps.length;
const store=new Map(boot.mine.map(r=>[r.appId,r]));
const voter={id:'u'+boot.userId,name:boot.name};
const card=(id,obj,at)=>({...obj,appId:id,voter:voter.name,id:voter.id,schema:'insiyab.vote/4.0',updatedAt:at});
const mine=()=>[...store.values()].filter(v=>v.submitted).map(v=>card(v.appId,v.submitted,v.submittedAt)).sort((a,b)=>a.appId-b.appId);
const saved=id=>store.get(id)?.submitted?card(id,store.get(id).submitted,store.get(id).submittedAt):null;
const unfinished=id=>store.get(id)?.draft;
const lastEdited=()=>[...store.values()].filter(r=>r.draft||r.submitted).sort((a,b)=>b.modified.localeCompare(a.modified))[0];
// Hide the reserved Odoo slot without renumbering options or rating keys.
const hasOfficial=visibleStyles.includes('odoo');
const hideOfficial=a=>!hasOfficial&&!a.customApp&&!a.artwork?.[selection?.style||prefs.theme];
const applicable=c=>c.kind==='native'?fields.filter(k=>k!=='idea'):[...fields];
const ideaName=c=>c.kind==='native'?'أيقونة النمط':appData(c.appId).ideas[c.idea-1][0];
const totalIcons=a=>a.ideas.reduce((n,i)=>n+i.length-2,0)-Number(hideOfficial(a));
const displayNumber=c=>designId(c)-Number(hideOfficial(appData(c.appId)));
const storageKey='insiyab-display:'+boot.userId;
const referenceApp=eligibleApps.find(a=>a.id===POS)?.id||eligibleApps[0]?.id;
let prefs={tiles:true,theme:visibleStyles.includes('naht')?'naht':visibleStyles[0],original:false,dark:false,legacyOrder:false},draft,selection,route='',dialog='',dirty=false,sz=120,toastTimer,colorFrame,sessionColor=['#F34C26','#FFB435','#FF8152'],activeId=referenceApp;
const endpoint='/rounds/'+boot.id+'/';
async function api(path,data=null){
 const opt=data?{method:'POST',headers:{'X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value},body:data instanceof FormData?data:JSON.stringify(data)}:{};
 if(data&&!(data instanceof FormData))opt.headers['Content-Type']='application/json';
 const response=await fetch(endpoint+path,opt);
 if(response.redirected||response.status===403)throw Error('انتهت الجلسة أو لا تملك الصلاحية. أعد تسجيل الدخول.');
 const value=await response.json();
 if(!response.ok)throw Error(value.error||'تعذّر تنفيذ العملية.');
 return value;
}
const appIndex=new Map(apps.map(a=>[a.id,a]));
const appData=id=>appIndex.get(id),currentApp=()=>appData(activeId),look=()=>selection;
const count=(s,id=activeId,native=true)=>s==='odoo'&&!native?3:appData(id).tones[s].length;
const nativeSlot=(id,style)=>appData(id).native[style];
const isNative=(id,s,i,v)=>{const [u,k]=nativeSlot(id,s);return u===i&&k===v};
const styleNames=Object.fromEntries(visibleStyles.map(k=>[k,styles[k][0]]));
const stonePairs={ember:['#EF5128','#FCB54A'],mint:['#056563','#56D6A5'],ocean:['#095B92','#64DAD7']};
const odooExtra=id=>id===64||id===66;
const hasOrbit=a=>!!(a?.artwork?.naht||a&&!a.customApp&&a.orbit&&a.images.naht&&Array.isArray(a.view)&&visibleStyles.includes('naht'));
const firstVariant=(a,s,i)=>i===1&&s!=='odoo'&&!a.customApp&&!a.artwork?.[s]?1:0;
function sourceHint(id,s,token=''){
 const a=appData(id);
 if(token){
  const item=a.extras?.[token];
  return item?.byStyle?.[s]?'رمز مرفوع لهذا النمط':item?'رمز مرفوع':'بديل'
 }
 if(a.artwork?.[s])return 'أيقونة النمط · '+styleNames[s];
 if(a.customApp)return 'رمز التطبيق المخصّص';
 if(a.customImages?.includes(s))return 'رمز مخصّص لهذا النمط';
 return s==='odoo'?(odooExtra(id)?'تصميم مكمّل بأسلوب أودو الحديث':id<=63?'من ملف أودو ٢٠ المرفق':'من موارد أودو العامة'):s==='classic'?oldOrder.includes(id)||id>=68&&id<=71?'رمز أودو القديم':'تصميم مكمّل بأسلوب أودو القديم':s==='naht'?'مجسّم نَحْت V2.0 المعتمد':'رمز النمط الأصلي';
}
function extraFor(id,i,v,s){
 const a=appData(id),item=a.extras?.[a.ideas[i-1][2+v][1]];
 return item?.byStyle?.[s]||item
}
function paletteVals(s,p,id=activeId,native=true,extra=null){
 let a=appData(id),n=extra?.colors?.length||count(s,id,native);
 if(p==='default'){const v=extra?.colors||a.tones[sourceKey(a,s)];return [...v,...['#FBB945','#985184','#F78613'].filter(h=>!v.includes(h))].slice(0,n)}
 if(p==='custom')return sessionColor.slice(0,n);
 if(!extra&&n===2&&s==='naht'&&Object.hasOwn(stonePairs,p)&&colors[p].slice(1).join('')===({ember:'#F34C26#FFB435#FF8152',mint:'#05645F#44D6A6#F0AF32',ocean:'#265CF4#08BDBB#212C50'})[p])return [...stonePairs[p]];
 if(!extra&&n===2&&s==='classic')return [colors[p][1],'#FFFFFF'];
 const list=colors[p].slice(1);if(n>3)list.push(...[.66,1.33,.46].map((gain,i)=>'#'+[1,3,5].map(j=>Math.min(255,Math.round(parseInt(list[i].slice(j,j+2),16)*gain)).toString(16).padStart(2,'0')).join('').toUpperCase()));
 return list.slice(0,n)
}
function packOption(id,s,i,v,p,vals){
 const a=appData(id),native=i===null,slot=native?'native':i+'-'+v;
 const record=a.sheets[s][slot],extra=record.colors?record:null;
 const base=paletteVals(s,p==='custom'?'default':p,id,true,extra);
 const custom=vals||sessionColor;
 return {appId:id,style:s,idea:i,variant:v,palette:p,kind:native?'native':'design',
  artworkId:record.id,ref:native?s:'',colors:p==='custom'?base.map((h,j)=>custom[j]||h):base}
}
function styleAllows(a,s,i,v){
 const key=a.ideas[i-1]?.[2+v]?.[1],only=a.extras?.[key]?.onlyStyle;
 return !only||only===s
}
function option(id,s,i,v,p='default',vals=null){
 if(i&&!styleAllows(appData(id),s,i,v))return original(id,s,p);
 if(appData(id).artwork?.[s]&&(i===null||i<=5&&v<4))return packOption(id,s,i,v,p,vals);
 if(v===0&&firstVariant(appData(id),s,i)===1){
  if(hasOfficial)return original(id,'odoo');
  v=1;
 }
 const ref=isNative(id,s,i,v)?s:'',extra=!ref&&extraFor(id,i,v,s);
 return {appId:id,style:s,idea:i,variant:v,palette:p,colors:p==='custom'&&vals&&vals.length===(extra?.colors?.length||count(s,id,ref))?[...vals]:paletteVals(s,p,id,ref,extra),ref}
}
function original(id,s,p='default'){
 const [i,v]=nativeSlot(id,s);return option(id,s,i,v,p)
}
function withStyle(c,s,reset=false){
 const p=reset?'default':c.palette;
 if(c.ref)return original(c.appId,s,p);
 return option(c.appId,s,c.idea,c.variant,p)
}
function withPalette(c,p){
 if(c.artworkId)return packOption(c.appId,c.style,c.idea,c.variant,p);
 return {...c,palette:p,colors:paletteVals(c.style,p,c.appId,c.ref,!c.ref&&extraFor(c.appId,c.idea,c.variant,c.style))}}
const newVote=id=>({schema:'insiyab.vote/4.0',id:voter.id,appId:id,updatedAt:stamp(),voter:voter.name,note:'',samples:{},choice:runoff?copy(boot.shortlist[id][0]):original(id,prefs.theme),ratings:{idea:{},icon:{},style:{},palette:{}}});
const refName=s=>'أصل '+styleNames[s];
const designName=c=>c.ref?nativeSlot(c.appId,c.style)[2]:appData(c.appId).ideas[c.idea-1][2+c.variant][0];
const palName=c=>c.palette==='default'?'ألوان النمط':c.palette==='custom'?'ألوان مخصّصة':colors[c.palette][0];
const tags=c=>({idea:c.kind==='native'?null:'idea-'+c.idea,icon:c.artworkId||(c.ref?'ref-'+c.ref:'mark-'+c.idea+'-'+c.variant),style:c.style,palette:'hex-'+c.colors.join(',')});
function describe(r){
 const c=r.choice,k=tags(c),scores=Object.fromEntries(fields.map(f=>[f,r.ratings[f][k[f]]||0]));
 return {app:app(r.appId),idea:ideaName(c),icon:designName(c),style:styleNames[c.style],palette:palName(c),scores}
}
function persist(){
 try{localStorage.setItem(storageKey,JSON.stringify(prefs));localStorage.setItem('insiyab-mode',prefs.dark?'dark':'light')}catch{$('storageMsg').hidden=false}
}
try{
 const v=JSON.parse(localStorage.getItem(storageKey)||'{}');
 prefs.dark=localStorage.getItem('insiyab-mode')==='dark';prefs.tiles=v.tiles!==false;
 prefs.original=v.original===true;prefs.legacyOrder=v.legacyOrder===true;
 if(visibleStyles.includes(v.theme))prefs.theme=v.theme
}catch{}
let homeY=0,filter='all',term='',viewer=null,timeout,change=0,backTo,queue=Promise.resolve(),submitting=false;
function begin(id){
 if(!appData(id)||(runoff&&!boot.shortlist[id]))return;
 if(route==='home'){
  homeY=scrollY;
  gridPosition=query('#launchGrid .app').findIndex(b=>+b.dataset.index===id);
  if(!navigating){
   rememberGrid(id);
   history.pushState({...history.state,fromGrid:true,app:id},'')
  }
 }
 activeId=id;
 explicitPick=explicitDrafts.has(id);
 const resume=unfinished(id)&&!(locked&&personalPreviewActive);
 draft=copy(resume?card(id,unfinished(id),store.get(id).modified):saved(id)||newVote(id));
 startAngles();selection=draft.choice;draft.samples??={};
 dirty=false;sz=120;reading=false;keepCustom=selection.palette==='custom';
 sessionColor=[...selection.colors,...['#F34C26','#FFB435','#FF8152','#712258','#F5BCE3','#135547'].slice(selection.colors.length)];
 votePage()
}
const statusNote=t=>{if($('draftState'))$('draftState').textContent=t};
function changed(){
 if(!isOpen||route!=='vote'||submitting)return;
 dirty=true;change++;statusNote('جارٍ حفظ المسودة…');
 clearTimeout(timeout);timeout=setTimeout(()=>writeCard('draft'),650)
}
// A lost draft response may still have committed. Never guess its revision.
const uncertainDrafts=new Set();
function writeCard(op){
 clearTimeout(timeout);
 const id=activeId,seq=change,explicit=explicitPick;
 const vote=copy({choice:selection,ratings:draft.ratings,note:draft.note,samples:draft.samples});
 if(draft.viewVote&&angleEligible(selection))vote.viewVote=copy(draft.viewVote);
 const save=async()=>{
  // Run after earlier writes, including an autosave racing with discard.
  if(op==='discard'&&!unfinished(id)){
   if(!uncertainDrafts.has(id))return true;
   statusNote('تعذّر التحقق من المسودة. حدّث الصفحة لمراجعة النسخة قبل تجاهلها.');
   return false
  }
  try{
   const row=await api('vote/'+id+'/',{vote,viewProtocol:1,operation:op,revision:store.get(id)?.revision||0});
   uncertainDrafts.delete(id);store.set(id,row);trackChoice(row,explicit);
   if(seq===change&&activeId===id){dirty=false;if(op==='draft')statusNote('حُفظت المسودة في حسابك')}
   resumeButton();return true
  }catch(e){
   if(op==='draft')uncertainDrafts.add(id);
   const message=(op==='discard'?'تعذّر التجاهل. ':'تعذّر الحفظ. ')+e.message;
   statusNote(message);notify(message);return false
  }
 };
 queue=queue.then(save,save);return queue
}
async function submitCard(op,next){
 if(!isOpen||submitting)return;
 submitting=true;cancelAnimationFrame(colorFrame);
 main.inert=modal.inert=true;
 const ok=await writeCard(op);
 main.inert=modal.inert=false;submitting=false;
 if(!ok)return;
 dirty=false;hide();
 if(op==='submit')home(true,false,'حُفظ تصويتك.')
 else if(op==='discard')home(true,false,'تم تجاهل التغييرات. لم يتغيّر تصويتك المحفوظ.')
 else next()
}
function commit(){submitCard('submit')}
function canLeave(next){
 if(submitting)return;
 if(route!=='vote'||!dirty){hide();next();return}
 submitCard('draft',next)
}
function resumeButton(){
 const last=lastEdited();
 $('resume').innerHTML=last&&route!=='vote'?`<button class="text" data-do="app" data-index="${last.appId}">${last.draft?'متابعة':'آخر اختيار'} · ${app(last.appId)}</button>`:''
}
function notify(t){
 const n=$('toast'); if(n.parentElement!==(modal.open?modal:document.body))(modal.open?modal:document.body).append(n);
 clearTimeout(toastTimer);n.textContent=t;n.hidden=false;toastTimer=setTimeout(()=>n.hidden=true,3900)
}
// Only the current tab's history holds display context. Never store a ballot here.
let gridPosition=0,navigating=false,returnMessage='';
function rememberGrid(focus=0){
 if(route!=='home')return;
 history.replaceState({scope:previewKey,term,filter,homeY:scrollY,focus,gridPosition,
  theme:prefs.theme,original:prefs.original,personal:personalPreviewActive},'')
}
function restoreGrid(state){
 if(state?.scope!==previewKey)return;
 ({term,filter,homeY,gridPosition}=state);
 if(visibleStyles.includes(state.theme))prefs.theme=state.theme;
 prefs.original=state.original;personalPreviewActive=state.personal;
 if(state.focus)activeId=state.focus
}
function header(page){
 route=page;document.body.dataset.route=page;resumeButton();
 const url=new URL(location.href);url.searchParams.delete('app');url.searchParams.delete('page');
 url.searchParams.set('round',boot.id);
 if(page==='vote')url.searchParams.set('app',activeId);
 else if(page!=='home')url.searchParams.set('page',page);
 const state=history.state;
 history.replaceState(page==='vote'&&state?.scope===previewKey?state:null,'',url);
 const progress=$('roundProgress');
 if(progress)progress.hidden=page!=='home';
 const tilesBtn=$('tilesBtn');
 tilesBtn.hidden=!['home','winners'].includes(page)||page==='home'&&engine(prefs.theme)==='classic';
 tilesBtn.setAttribute('aria-checked',String(!tilesBtn.hidden&&prefs.tiles));
 tilesBtn.title=prefs.tiles?'إخفاء خلفية الرموز':'إظهار خلفية الرموز';
 $('toast').hidden=true;
 for(const link of query('[data-section-links] a')){
  if(link.dataset.view===(page==='vote'?'home':page)){
   link.setAttribute('aria-current','page');
   $('sectionTitle').textContent=link.getAttribute('aria-label')
  }else link.removeAttribute('aria-current')
 }
 window.scrollTo(0,0)
}
function hide(){
 if(viewer){viewer.destroy();viewer=null}
 if(modal.contains($('toast')))document.body.append($('toast'));
 if(dialog==='sheet'&&$('panel'))$('side').append($('panel'));
 if(modal.open)modal.close();modal.innerHTML='';dialog='';document.body.classList.remove('locked')
}
function show(id,title,content,cls=''){
 hide();$('toast').hidden=true;dialog=id;
 modal.className=cls;modal.innerHTML=`<div class="dialogHead row between"><h2 id="modalTitle">${title}</h2><button data-do="close" class="iconBtn" aria-label="إغلاق">${ui('close')}</button></div><div class="dialogBody">${content}</div>`;
 document.body.classList.add('locked');modal.showModal();modal.scrollTop=0;
}
