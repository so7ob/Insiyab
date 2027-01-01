document.addEventListener('click',e=>{
 const b=e.target.closest('button[data-do]');if(!b)return;
 const v=b.dataset.val,task=b.dataset.do;
 if(runoff&&['style','palette','ref','idea','icon','defaults','swap','references'].includes(task))return;
 if(locked&&route==='vote'&&['star','save','discard'].includes(task)){notify('أُغلقت الجولة. التقييم للقراءة فقط.');return}
 if(locked&&['style','palette','ref','icon','defaults','swap','finalist'].includes(task))statusNote('معاينة فقط · لن تتغيّر النتيجة')
 switch(task){
  case 'artTab':if(!runoff){artTab=v;paintVote()}break;
  case 'editIcon':canLeave(()=>openEditor(true));break;
  case 'view':adjustAngle();break;
  case 'clearAngle':clearAngle();break;
  case 'approveAngle':approveAngle(+v);break;
  case 'orbit':explore();break;
  case 'spin':viewer?.rotate(+v,0);break;
  case 'scale':viewer?.zoom(+v);break;
  case 'reset3d':viewer?.reset();if($('tilt')){$('tilt').value=18;viewer?.angle(18);$('deg').textContent='18°'}break;
  case 'detailPos':show('glint','تفصيل اللمعة','<img style="width:100%" src="'+detailPos+'" alt="انعكاس الإضاءة على شاشة جهاز الدفع"><button class="text" data-do="orbit">العودة إلى المجسّم</button>');break;
  case 'credits':credits();break;
  case 'locate':locate();break;
  case 'resetFilters':term='';filter='all';home();break;
  case 'compareMode':armComparison(b.getAttribute('aria-pressed')!=='true');break;
  case 'cmpSize':resizeComparison(b);break;
  case 'app':
   if(route==='home'&&b.matches('#launchGrid .app')&&
      (e.ctrlKey||e.metaKey||main.querySelector('[data-do=compareMode][aria-pressed=true]'))){
    e.preventDefault();compareIcon(+b.dataset.index);
   }else begin(+b.dataset.index);
   break;
  case 'start':hide();home();break;
  case 'mode':prefs.dark=!prefs.dark;scheme();persist();
   if(!visibleStyles.length)break;
   if(route==='home')home(false,true);
   else if(route==='vote'){if(!runoff&&selection.palette==='default')selection.colors=withPalette(selection,'default').colors;paintVote()}
   else if(route==='mine')summary();else if(route==='winners')renderWinners();else results();break;
  case 'help':help();break;
  case 'close':hide();break;
  case 'home':if(dialog==='archived')hide();canLeave(()=>home(route==='vote'));break;
  case 'results':canLeave(results);break;

  case 'saveSelection':savePersonalPreview();break;
  case 'personalPreview':
   if(route!=='home')break;
   personalPreviewActive=!personalPreviewActive;rememberPreview();home(false,true);
   main.querySelector('.personalTab')?.focus({preventScroll:true});break;
  case 'theme':case 'tiles':case 'oldOrder':
   if(task==='tiles'){if(route==='winners'){prefs.tiles=!prefs.tiles;persist();renderWinners();break}if(engine(prefs.theme)==='classic'||route!=='home')break;prefs.tiles=!prefs.tiles}
   else if(task==='oldOrder')prefs.legacyOrder=!prefs.legacyOrder;
   else{
    if(!visibleStyles.includes(v))break;
    personalPreviewActive=false;rememberPreview();prefs.theme=v;
    if(dialog==='editions')hide()
   }
   persist();home(false,true);break;
  case 'mine':case 'original':
   prefs.original=task==='original';persist();home(false,true);break;
  case 'icon':
   pick(+v,+b.dataset.v,true);break;
  case 'idea':{
   const first=b.closest('article').querySelector('[data-do=icon]');
   if(first){first.focus({preventScroll:true});first.scrollIntoView({block:'nearest'})}
   else notify('لا تتوفر رسوم لهذه الفكرة في النمط الحالي.');
   break
  }
  case 'analysis':reading=!reading;$('analysis').hidden=!reading;b.setAttribute('aria-expanded',reading);break;
  case 'star':rate(b.dataset.key,+v,b);break;
  case 'size':sz=+v;preview();break;
  case 'styles':case 'palettes':case 'references':gallery(task);break;
  case 'ref':useRef(v);break;
  case 'style':takeStyle(v);break;
  case 'palette':takePalette(v);break;
  case 'defaults':autoPalette=true;updateLook(withStyle(look(),look().style,true));updateGallery();break;
  case 'swap':keepCustom=true;[sessionColor[0],sessionColor[1]]=[sessionColor[1],sessionColor[0]];takePalette('custom');break;
  case 'sheet':openSheet();break;
  case 'zoom':openZoom();break;
  case 'save':commit();break;
  case 'summary':canLeave(summary);break;
  case 'winners':canLeave(winners);break;
  case 'finalist':explicitPick=isOpen;choose(copy(boot.shortlist[activeId][+v]));break;
  case 'discard':
    if(!dirty&&!unfinished(activeId)){home(true);break}
    if(confirm('تجاهل التغييرات غير المقدمة والعودة إلى التطبيقات؟'))submitCard('discard');
    break;
  case 'import':$('files').click();break;
  case 'sort':ranking=v;renderResults(true);break;
  case 'rankApp':hide();header('results');groupApp=+v;renderResults();$('breakdown').scrollIntoView({block:'start'});break;
  case 'allStyles':groupApp=0;renderResults();break;
  case 'approve':approve(+v);break;
  case 'winnerMode':winnerMode=v;renderWinners();break;
  case 'winnerInfo':winnerInfo(+v);break;
  case 'inspectChoice':inspectChoice(+v);break;
  case 'entry':showRecord(+v);break;
  case 'refresh':results();break;
 }
});
document.addEventListener('input',e=>{
 const el=e.target;
 if(el.id==='roundSelect'){canLeave(()=>location.assign('/?round='+el.value));return}
 if(el.id==='search'){term=el.value;grid();rememberGrid()}
 if(el.id==='status'){filter=el.value;grid();rememberGrid()}
 if(el.id==='tilt'){viewer?.angle(+el.value);$('deg').textContent=el.value+'°'}
 if(el.id==='groupId'){groupApp=+el.value;renderResults(true)}
 if(el.id==='name'||el.id==='note'){draft[el.id==='name'?'voter':'note']=el.value;changed()}
 if(el.dataset.pick!==undefined)changeColor(+el.dataset.pick,el.value);
 if(el.dataset.hex!==undefined){
  const val=el.value.trim().replace(/^#/,'');el.setAttribute('aria-invalid',!/^[0-9a-fA-F]{6}$/.test(val));
  if(/^[0-9a-fA-F]{6}$/.test(val))changeColor(+el.dataset.hex,'#'+val)
 }
});
document.addEventListener('focusout',e=>{
 const el=e.target;
 if(el.dataset.hex!==undefined){
  if(el.getAttribute('aria-invalid')==='true')notify('أدخل ست خانات للون. احتفظنا بآخر قيمة صحيحة.');
  if(!selection)return;el.value=look().colors[+el.dataset.hex]||'';el.removeAttribute('aria-invalid')
 }
});
$('files').addEventListener('change',e=>{const list=[...e.target.files];e.target.value='';if(list.length)loadFiles(list)});
modal.addEventListener('cancel',e=>{e.preventDefault();hide()});
modal.addEventListener('click',e=>{if(e.target===modal){const b=modal.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)hide()}});
window.addEventListener('resize',()=>{if(dialog==='sheet'&&!mobile())hide();if(route==='vote')keepVisible()});
window.addEventListener('beforeunload',e=>{if(route==='vote'&&dirty){e.preventDefault();e.returnValue=true}});
query('[data-u]').forEach(el=>el.innerHTML=ui(el.dataset.u));
scheme();
const desktopToolbar=matchMedia('(min-width:1000px)');
function placeRound(){
 const round=document.querySelector('.roundbar');
 if(desktopToolbar.matches)document.querySelector('.page-tools').before(round);
 else document.querySelector('.page-toolbar').after(round)
}
desktopToolbar.addEventListener('change',placeRound);
placeRound();
const params=new URLSearchParams(location.search);
const screens={results,winners,mine:summary};
const openPage=screens[params.get('page')];
// Normal links still support opening a new tab. In this tab, protect pending drafts.
$('sidebar').addEventListener('click',event=>{
 const link=event.target.closest('a');
 if(!link||event.defaultPrevented||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
 event.preventDefault();
 const view=link.dataset.view;
 canLeave(()=>{
  if(visibleStyles.length&&view==='home')home(route==='vote');
  else if(visibleStyles.length&&Object.hasOwn(screens,view))screens[view]();
  else if(view==='editor')openEditor(false);
  else location.assign(link.href)
 })
});
$('signout').addEventListener('submit',event=>{
 if(!submitting&&!(route==='vote'&&dirty))return;
 event.preventDefault();
 canLeave(()=>$('signout').requestSubmit())
});
history.scrollRestoration='manual';
const initialGrid=history.state?.scope===previewKey?history.state:null;
restoreGrid(initialGrid);
window.addEventListener('popstate',async event=>{
 const target=event.state;
 if(target?.scope!==previewKey||navigating)return;
 if(submitting){history.forward();return}
 navigating=true;
 try{
  if(route==='vote'&&dirty){
   let savedDraft=false;
   await submitCard('draft',()=>{savedDraft=true});
   if(!savedDraft){history.forward();return}
  }
  hide();restoreGrid(target);
  if(target.fromGrid){
   if(route!=='vote'||activeId!==target.app)begin(target.app)
  }else{
   home(true);
   if(returnMessage)notify(returnMessage)
  }
 }finally{navigating=false;returnMessage=''}
});
if(!visibleStyles.length){
 $('tilesBtn').hidden=true;
 main.innerHTML='<div class="wrap"><div class="box empty"><h2>لا توجد أنماط متاحة في هذه الجولة</h2><p>اختر جولة أخرى من القائمة أو فعّل نمطًا في استوديو التصميم.</p></div></div>';
}else if(typeof openPage==='function'&&[results,winners,summary].includes(openPage))openPage();
else if(eligibleApps.some(a=>a.id===+params.get('app')))begin(+params.get('app'));
else home(!!initialGrid);


// Keep the return address in this tab only. The ballot resumes from the server.
function openEditor(copyCurrent){
 const q=new URLSearchParams();
 if(copyCurrent){
  const c=selection;
  q.set('round',boot.id);q.set('app',currentApp().slug);
  q.set('style',c.style==='nuqta'&&prefs.dark?'nuqtaDark':c.style);
  q.set('slot',c.ref?'n':c.idea+'-'+c.variant)
 }
 try{
  const id=uid(),key='editor-return-'+boot.userId+'-'+boot.id+'-'+id;
  const prior=new URL(location.href);prior.searchParams.set('round',boot.id);
  prior.searchParams.set('resumeEditor',id);
  if(route==='vote')prior.searchParams.set('app',activeId);
  sessionStorage.setItem(key,JSON.stringify({term,filter,homeY,y:scrollY}));
  history.replaceState(history.state,'',prior)
 }catch{}
 location.assign(copyCurrent?'/editor/?'+q:'/editor/')
}
function returnFromEditor(){
 if(!params.has('resumeEditor'))return;
 try{
  const key='editor-return-'+boot.userId+'-'+boot.id+'-'+params.get('resumeEditor');
  const context=JSON.parse(sessionStorage.getItem(key));
  if(!context)return;
  sessionStorage.removeItem(key);
  ({term,filter,homeY}=context);
  if(route==='home')home();
  requestAnimationFrame(()=>scrollTo(0,context.y));
  params.delete('resumeEditor');history.replaceState(history.state,'','/?'+params)
 }catch{}
}
returnFromEditor();
