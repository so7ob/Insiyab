let autoPalette=true;
const shortPal={default:'النمط',ember:'مرجاني',mint:'نعناعي',ocean:'بحري',formal:'أودو',plum:'بنفسجي',orchid:'نيلي',berry:'توتي',sand:'نحاسي',custom:'مخصّص'};
for(const key of keys(colors))if(!shortPal[key])shortPal[key]=colors[key][0];
let artTab='design';
function votePage(){
 artTab=selection.kind||'design';
 header('vote');
 autoPalette=look().palette==='default';
 main.innerHTML=`<div class="wrap">
 <div class="intro"><button data-do="home" class="iconBtn" aria-label="العودة إلى التطبيقات">${ui('back')}</button>
 <div id="brandMark" class="appLogo"></div>
 <div class="introText"><h1>${app(activeId)}</h1><p>${currentApp().group} &nbsp;·&nbsp; ${saved(activeId)?'تعديل التصويت':'اختر الرسم وقيّم كل بند على حدة'}</p></div>
 <button class="ghost refsBtn" aria-label="أصول الأنماط" data-do="references">${ui('layers')}<span>أصول الأنماط</span></button>
 ${hasOrbit(currentApp())?`<button class="ghost spinBtn" aria-label="تدوير مجسّم نَحْت" data-do="orbit" title="استكشاف مجسّم نَحْت المعتمد">${ui('cube')}<span>مجسّم نَحْت</span></button>`:''}</div>
 <div class="work"><section class="chooser">
 <div class="strips box"><div class="railTip">مرّر الشريط أو اضغط على عنوانه لعرض كل الخيارات.</div>
 <div class="ribbon"><button class="stripLabel" data-do="styles" aria-label="عرض كل الأنماط">${ui('layers')}النمط${ui('expand')}</button><div id="styles" class="rail"></div></div>
 <div class="ribbon"><button class="stripLabel" data-do="palettes" aria-label="عرض كل قوالب الألوان">${ui('color')}الألوان${ui('expand')}</button><div id="palettes" class="rail"></div></div>
 <div id="edit"></div>
 </div>
 <div id="artTabs" class="switch" hidden></div>
 <div class="sectionTitle row between"><h2>الأفكار والرموز</h2><span class="small muted">الأفكار ${num(currentApp().ideas.length)} &nbsp;·&nbsp; الرموز ${num(totalIcons(currentApp()))}</span></div>
 <div id="cards" class="cards"></div>
 </section>
 <div id="side"><aside class="box" id="panel" aria-label="بطاقة التصويت">
 <div class="panelHead row between"><h2>بطاقة التصويت</h2><button data-do="zoom" class="iconBtn" aria-label="تكبير الرمز" title="تكبير الرمز">${ui('expand')}</button></div>
 <div class="ballotBody"><div id="preview" aria-live="polite"></div><div id="stars"></div>
 <details id="extra" ${draft.note?'open':''}><summary>حسابي وملاحظاتي <span class="muted">اختياري</span>${ui('down')}</summary>
 <label>اسم المصوّت<input id="name" readonly autocomplete="off" maxlength="60" placeholder="الاسم" value="${E(draft.voter)}"></label>
 <label>ملاحظاتك<textarea rows="2" id="note" ${locked?"readonly":""} maxlength="1000" placeholder="ما الذي تقترح تغييره؟">${E(draft.note)}</textarea></label></details>
 <button class="text wide cancel" data-do="home">${isOpen?"العودة وتركها مسودة":"العودة للتطبيقات"}</button>${isOpen?`<button class="text wide dangerText" data-do="discard">تجاهل المسودة</button>`:""}</div>
 <footer class="ballotFooter"><p class="draftNote" id="draftState" role="status">${locked?"قراءة فقط":!isOpen?"معاينة":unfinished(activeId)?"تتابع مسوّدة خاصة لم تدخل في النتائج":saved(activeId)?"تصويت محفوظ · التعديلات مسودة خاصة":"تُحفظ التعديلات كمسودة خاصة"}</p><button ${!isOpen?"hidden":""} class="primary wide save" data-do="save">${ui('save')}حفظ التصويت والعودة</button></footer></aside></div></div>
 <div class="mobileBar" id="mobile"></div></div>`;
 paintVote(true);fitBallot()
}
function fitBallot(){
 const side=$('side');
 if(!side)return;
 const viewport=window.visualViewport;
 const height=viewport?.height||innerHeight;
 document.documentElement.style.setProperty('--ballot-height',height+'px');
 side.style.setProperty('--panel-top',Math.max(14,side.getBoundingClientRect().top-(viewport?.offsetTop||0))+'px')
}
new ResizeObserver(fitBallot).observe(document.querySelector('.page-toolbar'));
window.addEventListener('scroll',fitBallot,{passive:true});
window.addEventListener('resize',fitBallot);
window.visualViewport?.addEventListener('resize',fitBallot);
function styleChoice(k){return withStyle(look(),k,autoPalette)}
function strips(){
 const c=look();
 $('styles').innerHTML=visibleStyles.map(s=>`<button data-do="style" data-val="${s}" aria-pressed="${s===c.style}" title="${styles[s][1]}">${mark(styleChoice(s))}<span>${styles[s][0]}</span></button>`).join('');
 $('palettes').innerHTML=['default',...keys(colors),'custom'].map(p=>`<button data-do="palette" data-val="${p}" aria-pressed="${p===c.palette}" title="${p==='default'?'ألوان النمط':colors[p]?.[0]||'حدّد الألوان بنفسك'}">${p==='custom'?ui('pen'):swatch(withPalette(c,p).colors)}<span>${shortPal[p]}</span></button>`).join('');
 keepVisible();
}
function keepVisible(){
 for(const el of query('.rail [aria-pressed=true]')){
  const box=el.parentElement.getBoundingClientRect(),item=el.getBoundingClientRect();
  if(item.left<box.left||item.right>box.right)el.parentElement.scrollLeft+=item.left+item.width/2-box.left-box.width/2
 }
}
function colorEdit(prefix=''){
 const c=look();
 const labels=c.style==='classic'&&c.colors.length===2?['الخلفية','الرمز']:['الرئيسي','الثانوي',c.style==='nuqta'?'النقطة':c.style==='odoo'?'التقاطع':'التفاصيل','الرابع','الخامس','السادس'];
 return `<div class="editor" data-colors="${c.colors.length}">${c.colors.map((h,i)=>`<div class="colorBox"><label for="${prefix}picker${i}">${labels[i]}</label><div><input type="color" data-pick="${i}" id="${prefix}picker${i}" value="${h}"><input type="text" dir="ltr" spellcheck="false" maxlength="7" aria-label="قيمة اللون ${labels[i]} HEX" data-hex="${i}" value="${h}"></div></div>`).join('')}<button class="iconBtn" ${c.colors.length===1?'hidden':''} title="تبديل اللونين" aria-label="تبديل اللونين" data-do="swap">${ui('reset')}</button></div>`
}
let reading=false;
function voteCards(){
 const c=selection;
 const tabs=$('artTabs'),packed=!!currentApp().artwork?.[c.style];
 tabs.hidden=!packed;
 tabs.innerHTML=packed?['native','design'].map(k=>`<button data-do="artTab" data-val="${k}" aria-pressed="${artTab===k}">${k==='native'?'أيقونة النمط':'الأفكار والرموز'}</button>`).join(''):'';
 const native=packed&&artTab==='native';
 main.querySelector('.sectionTitle').hidden=!!native;
 if(native){
  const base=c.kind==='native'?c:original(activeId,c.style);
  $('cards').innerHTML=`<article class="box concept nativeChoice"><button class="graphic originalMark" aria-label="اختيار الأصل · ${designName(base)}" data-do="ref" data-val="${c.style}" aria-pressed="${c.kind==='native'}">${check()}${mark(base)}<span class="graphicLabel">${designName(base)}</span><span class="scoreHint" data-score="${base.artworkId}">${smallScore('icon',base.artworkId)}</span></button><div><b>أصل النمط · ${styleNames[c.style]}</b><p>${styles[c.style][1]}</p><small>${c.kind==='native'?'محدّد الآن':'اختر الرسم لتقييم الأصل'}</small></div></article>`;
  return
 }
 $('cards').innerHTML=currentApp().ideas.map(([title,desc],j)=>{
  const i=j+1;
  return `<article class="box concept ${i===c.idea?'current':''}" data-idea="${i}">
  <button data-do="idea" data-val="${i}" class="ideaHead" aria-label="تصفّح رسوم ${title}"><span class="code">${num(String(i).padStart(2,'0'))}</span><strong>${title}</strong><span class="scoreHint" data-score="idea-${i}">${smallScore('idea','idea-'+i)}</span></button>
  <p>${desc}</p><div class="pair">${currentApp().ideas[j].slice(2).map((_,v)=>{
   if(!styleAllows(currentApp(),c.style,i,v))return '';
   if(i===1&&v===0&&hideOfficial(currentApp()))return '';
   const choice=option(activeId,c.style,i,v,c.palette,c.colors),key=tags(choice).icon;
   const flag=currentApp().customApp&&choice.ref?'الرمز الأساسي':choice.ref==='odoo'?(odooExtra(activeId)?'بأسلوب أودو':'أودو الجديد'):choice.ref?'أصل النمط':'';
   return `<button class="graphic ${choice.ref?'originalMark':''}" aria-label="${designName(choice)} ${flag}" data-do="icon" data-v="${v}" data-val="${i}" aria-pressed="${i===c.idea&&v===c.variant}">${check()}${mark(choice)}<span class="graphicLabel">${designName(choice)}</span>${flag?'<span class="subtitle provenance">'+flag+'</span>':''}<span class="scoreHint" data-score="${key}">${smallScore('icon',key)}</span></button>`
  }).join('')}</div>
  ${!packed&&hasOfficial&&activeId===14&&i===1?`<button class="understand" data-do="analysis" aria-expanded="${reading}" aria-controls="analysis">${ui('bulb')}كيف تحوّلت مظلّة أودو إلى ثلاثة بدائل؟${ui('down')}</button>
  <div id="analysis" ${reading?'':'hidden'}><div class="material">${mark(original(activeId,'odoo'))}<div><strong>قراءة رمز أودو الحالي</strong><p>${firstLogic[0]} يظل شكلها مقروءًا عند تصغيره بفضل تكرار الحواف وغياب التفاصيل الدقيقة.</p></div></div>
  <div class="compareLogic">${firstLogic.slice(1).map((txt,v)=>`<div><strong>${titles[1][v+1]}</strong><p>${txt}</p></div>`).join('')}</div></div>`:''}</article>`
 }).join('')
}
const star=`<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M10.8 3.2Q12 .85 13.2 3.2L15.32 7.6Q15.58 8.08 16.17 8.16L21 8.87Q23.6 9.25 21.73 11.1L18.24 14.53Q17.86 14.92 17.96 15.53L18.77 20.25Q19.21 22.78 16.93 21.59L12.54 19.28Q12 19.01 11.46 19.28L7.07 21.59Q4.79 22.78 5.23 20.25L6.04 15.53Q6.14 14.92 5.76 14.53L2.27 11.1Q.4 9.25 3 8.87L7.83 8.16Q8.42 8.08 8.68 7.6Z"/></svg>`;
const smallScore=(f,k)=>draft.ratings[f][k]?num(draft.ratings[f][k])+star:'';
function preview(){
 $('brandMark').innerHTML=mark(selection,'',null,draft.viewVote?.view);
 paint($('brandMark'));
 const a=currentApp(),c=selection,token=c.ref?'':a.ideas[c.idea-1][2+c.variant][1];
 const note=c.ref?sourceHint(activeId,c.style):'الرسم '+num(displayNumber(c))+' من '+num(totalIcons(a))+
  (a.extras?.[token]?' · '+sourceHint(activeId,c.style,token):'');
 $('preview').innerHTML=`<button data-do="zoom" class="heroMark" aria-label="معاينة الرمز بحجم كبير">${mark(selection,'style="width:'+sz+'px;height:'+sz+'px"',null,draft.viewVote?.view)}</button>
 <div class="sizes">${[24,32,48,70,120].map(n=>`<button data-do="size" data-val="${n}" aria-pressed="${n===sz}">${n===120?'كبير':n}</button>`).join('')}</div>
 ${boot.editor?'<button class="text" data-do="editIcon">تحرير نسخة</button>':''}
 ${(boot.savedViews||boot.angleVoting)&&hasScene(c)?'<button class="text" data-do="view">ضبط الزاوية</button>':''}
 <div class="candidate">
 <strong>تقيّم الآن · ${designName(c)}</strong>
 <span>${c.ref?'أصل النمط':ideaName(c)} · ${styleNames[c.style]} · ${palName(c)}</span>
 <small>${note}${draft.viewVote?' · '+directionLabel(draft.viewVote.view):''}</small>
 ${!runoff&&c.kind&&artTab!==c.kind?`<p>${c.kind==='native'?'تتصفّح البدائل. ما يزال أصل النمط محددًا':'تتصفّح الأصل. ما يزال البديل محددًا'}</p>`:''}
 <button class="text" data-do="locate">انتقل إلى اختياري ${ui('down')}</button></div>`;
 paint($('preview'))
}
function ratePanel(){
 const d=describe(draft),labels={idea:'مدى ملاءمة المعنى للتطبيق',icon:'وضوح الرسم وتعبيره عن الفكرة',style:'جمال المعالجة البصرية',palette:'انسجام الألوان'};
 const active=applicable(selection),names={...dims,angle:'زاوية المجسّم'};
 if(angleEligible(selection)){
  active.push('angle');labels.angle='ما مدى وضوح الرمز من هذه الزاوية؟';
  d.angle=draft.viewVote?directionLabel(draft.viewVote.view):labels.angle;
  d.scores.angle=draft.viewVote?.stars
 }
 $('stars').innerHTML=active.map(k=>{
  return `<div class="rate"><div class="rateLabel" title="${labels[k]}"><b>${names[k]}</b><span>${d[k]}</span></div><div class="stars" role="group" aria-label="${labels[k]}">${[1,2,3,4,5].map(n=>`<button class="star ${n<=d.scores[k]?'on':''}" data-do="star" data-key="${k}" data-val="${n}" aria-pressed="${d.scores[k]===n}" aria-label="${names[k]}، ${num(n)} من ٥" title="${num(n)} من ٥">${star}</button>`).join('')}</div></div>`
 }).join('');
 if(draft.viewVote&&angleEligible(selection)&&isOpen)$('stars').insertAdjacentHTML('beforeend','<button class="text" data-do="clearAngle">إزالة اختيار الاتجاه</button>');
 $('mobile').innerHTML=`<button class="mobileSelect" data-do="sheet">${mark(selection,'',null,draft.viewVote?.view)}<span>تقيّم الآن · ${d.icon}<small>تقييم ${num(active.filter(k=>d.scores[k]).length)} من ${num(active.length)}</small></span></button><button class="primary" data-do="sheet">${ui('vote')}التقييم والحفظ</button>`;
 paint($('mobile'))
}
function rate(k,n,el){
 if(k==='angle')return rateAngle(n);
 const key=tags(selection)[k],map=draft.ratings[k];
 if(map[key]===n)delete map[key];else map[key]=n;
 if(k==='icon'){if(map[key])draft.samples[key]=copy(selection);else delete draft.samples[key]}
 const focus=el.matches(':focus-visible');changed();ratePanel();
 for(const e of query('[data-score]'))if(e.dataset.score===key)e.innerHTML=smallScore(k,key);
 if(focus)query(`[data-key="${k}"][data-val="${n}"]`)[0]?.focus({preventScroll:true})
}
function paintVote(reset=false){
 const focus=document.activeElement,remember=focus?.matches('button')&&focus.closest('.chooser')?[focus.dataset.do,focus.dataset.val,focus.dataset.v]:null;
 if(runoff){
  document.querySelector('.strips').hidden=true;document.querySelector('.refsBtn').hidden=true;
  document.querySelector('.sectionTitle').innerHTML='<h2>المرشحون في التصفية</h2>';
  $('cards').innerHTML=boot.shortlist[activeId].map((c,i)=>`<button class="box finalist graphic" data-do="finalist" data-val="${i}" aria-pressed="${JSON.stringify(c)===JSON.stringify(selection)}">${mark(c)}<b>${designName(c)}</b><span>${styleNames[c.style]} · ${ideaName(c)}</span>${swatch(c.colors)}</button>`).join('')
 }else{strips();voteCards()}
 preview();ratePanel();
 if(reset)$('edit').innerHTML=look().palette==='custom'?colorEdit():'';
 if(remember)query('.chooser button').find(b=>b.dataset.do===remember[0]&&b.dataset.val===remember[1]&&b.dataset.v===remember[2])?.focus({preventScroll:true});
 paint(main);
}
function updateLook(c){choose(c)}
function choose(c,reset=true){
 if(isOpen&&saved(activeId))explicitPick=true;
 switchAngle(c);selection=draft.choice=c;changed();paintVote(reset);
}
function changeColor(i,h){
 if(!/^#[\da-f]{6}$/i.test(h))return;
 if(isOpen&&saved(activeId))explicitPick=true;
 h=h.toUpperCase();keepCustom=true;sessionColor[i]=look().colors[i]=h;changed();autoPalette=false;
 for(const el of query(`[data-pick="${i}"],[data-hex="${i}"]`))if(el!==document.activeElement)el.value=h;
 cancelAnimationFrame(colorFrame);
 colorFrame=requestAnimationFrame(()=>{if(route!=='vote'||!$('styles'))return;paintVote();if(dialog==='palettes')updateGallery()})
}
function openSheet(){
 show('sheet','التقييم والحفظ','', 'sheet');query('.dialogBody',modal)[0].append($('panel'));
}
function openZoom(){
 const c=selection,d=describe(draft);
 show('zoom',app(activeId)+' · '+designName(c),`<div class="largeMark">${mark(c,'',null,draft.viewVote?.view)}</div>
 <p class="center">${d.idea} &nbsp;·&nbsp; ${d.style} &nbsp;·&nbsp; ${palName(c)}</p>
 ${(c.ref==='naht'||c.artworkId&&c.style==='naht')&&hasOrbit(currentApp())?`<p class="center small zoomLogic">${c.artworkId?designName(c):currentApp().idea}</p><div class="center"><button class="text" data-do="orbit">${ui('cube')}تدوير المجسّم</button></div>`:''}
 <div class="zoomRow">${[24,32,48,70].map(n=>`<div>${mark(c,'width="'+n+'" height="'+n+'"',null,draft.viewVote?.view)}<bdi>${n}px</bdi></div>`).join('')}</div>
 <button class="primary wide" data-do="close">العودة للتصويت</button>`);paint(modal)
}
function updateGallery(){
 const s=dialog==='styles',ref=dialog==='references',c=look();
 const values=ref||s?visibleStyles:['default',...keys(colors),'custom'];
 $('gallery').innerHTML=values.map(k=>{
  const d=ref?original(activeId,k):s?styleChoice(k):withPalette(c,k);
  const is=ref?selection.ref===k:(s?c.style===k:c.palette===k);
  return `<button class="option" data-do="${ref?'ref':s?'style':'palette'}" data-val="${k}" aria-pressed="${is}">${check()}${mark(d)}<b>${ref?styleNames[k]:s?styles[k][0]:palName(d)}</b>${!ref?s?`<span>${styles[k][1]}</span>`:swatch(d.colors):''}</button>`
 }).join('');paint($('gallery'))
}
function gallery(id){
 const ref=id==='references',s=id==='styles';
 show(id,ref?'رموز '+app(activeId)+' الأصلية':s?'اختيار النمط':'قوالب الألوان',`<p class="small">${ref?'اختر أصلًا لتقييمه بألوانه المعتمدة.':s?'اختر نمط الرسم. عند تحديد رمز أصلي تظهر أصول الأنماط الأخرى.':'تتغيّر ألوان الرموز مباشرة. اختر «مخصّص» لضبط كل لون.'}</p>
 <div id="gallery" class="gallery"></div><div id="modalEditor">${id==='palettes'&&look().palette==='custom'?colorEdit('m'):''}</div>
 <div class="dialogActions"><button class="primary" data-do="close">تم</button>${s?`<button class="ghost" data-do="defaults">ألوان النمط الأصلية</button>`:''}</div>`,'large');
 updateGallery()
}
function takeStyle(k){
 if(!visibleStyles.includes(k))return;
 updateLook(styleChoice(k));if(dialog==='styles')updateGallery()
}
function takePalette(k){
 if(k==='custom'&&!keepCustom&&look().palette!=='custom'){ 
  keepCustom=true;
  sessionColor.splice(0,look().colors.length,...look().colors);
 }
 autoPalette=k==='default';
 updateLook(withPalette(look(),k));
 if(dialog==='palettes'){
  updateGallery();$('modalEditor').innerHTML=k==='custom'?colorEdit('m'):'';
  if(k==='custom')$('modalEditor').scrollIntoView({block:'nearest'})
 }
}
function useRef(k){
 if(!visibleStyles.includes(k))return;
 artTab='native';explicitPick=isOpen;hide();autoPalette=true;choose(original(activeId,k));locate()
}
function locate(){
 if(dialog)hide();
 if(!runoff&&selection.kind&&artTab!==selection.kind){artTab=selection.kind;paintVote()}
 const b=main.querySelector('.graphic[aria-pressed=true]');if(!b)return;
 b.scrollIntoView({block:'center'});b.focus({preventScroll:true})
}
function pick(i,v,explicit=false){
 const same=selection.idea===i&&selection.variant===v;
 if(isOpen&&explicit&&!explicitPick){
  explicitPick=true;
  // Even the initial highlighted graphic can be a deliberate first choice.
  if(same&&(!saved(activeId)||unfinished(activeId)||dirty))changed()
 }
 if(same)return;
 const c=selection,n=option(activeId,c.style,i,v,c.palette,c.colors);
 if(c.artworkId||n.style!==c.style||c.colors.join()!=n.colors.join()){autoPalette=n.palette==='default';choose(n);return}
 switchAngle(n);selection=draft.choice=n;
 changed();
 for(const card of query('.concept')){
  const current=+card.dataset.idea===i;
  card.classList.toggle('current',current);
  for(const opt of query('.graphic',card))opt.setAttribute('aria-pressed',current&&+opt.dataset.v===v)
 }
 strips();preview();ratePanel();paint(main)
 if(mobile())$('mobile').classList.add('hasChoice')
}
const mobile=()=>matchMedia('(max-width:900px)').matches;
async function explore(){
 const a=currentApp();
 if(!hasOrbit(a))return;
 const packed=!!a.artwork?.naht;
 const c=packed?(selection.style==='naht'?selection:withStyle(selection,'naht')):null;
 if(packed&&!c.artworkId){notify('لا يوجد مجسّم لهذا الرسم.');return}
 const slot=packed&&c.kind==='design'?c.idea+'-'+c.variant:'native';
 const [azimuth,elevation]=packed?a.sheets.naht[slot].view:a.view;
 show('orbit',a.ar+' · نَحْت V2.0',`<div class="studio"><div class="liveArea"><canvas id="live"></canvas><img alt="${a.ar}" id="flat" hidden src="${packed?packURL(c):familySrc(a,'naht')}"></div>
 <div class="orbitActions" id="orbitTools"><button data-do="spin" data-val="25" aria-label="يمين">↷</button><button data-do="scale" data-val="1.16" title="تقريب">${ui('plus')}</button><button data-do="reset3d" title="الوضع الأصلي">${ui('reset')}</button><button data-do="scale" data-val="0.84" title="إبعاد">${ui('minus')}</button><button data-do="spin" data-val="-25" aria-label="يسار">↶</button></div>
 ${a.id===15&&slot==='native'?`<div class="lid"><label for="tilt">ميل الغطاء</label><input id="tilt" type="range" min="0" max="30" value="18"><output dir="ltr" id="deg">18°</output></div>`:''}
 <p class="small" id="viewTip">اسحب للتدوير، واستخدم العجلة أو إصبعين للتقريب.</p>
 <p class="small">${packed?designName(c):a.idea}</p>
 <div class="dialogActions"><button class="primary" ${runoff||slot!=="native"||!visibleStyles.includes("naht")?"hidden":""} data-do="ref" data-val="naht">${ui('check')}اختيار أصل نَحْت</button>${a.id===14&&slot==='native'?'<button class="ghost" data-do="detailPos">تفصيل اللمعة</button>':''}<button class="text" data-do="close">العودة</button></div></div>`,'studioDialog');
 const failed=()=>{if(!$('live'))return;$('live').hidden=true;$('flat').hidden=false;$('orbitTools').hidden=true;if($('tilt'))$('tilt').parentElement.hidden=true;$('viewTip').textContent='هذه الصورة الثابتة للمجسّم. يتطلّب التدوير دعم WebGL في المتصفح.'};
 const cv=$('live');try{
 const resp=await fetch(packed?packURL(c,'model'):a.orbit);
 if(!resp.ok)throw Error('GLB');
 const buf=await resp.arrayBuffer();if(!cv.isConnected)return;
 const atlas=packed?await embeddedPaint(buf,c.palette==='default'?null:c.colors):null;
 if(!cv.isConnected)return;
 viewer=wishViewer(cv,packed?buf:decompress(new Uint8Array(buf)),{atlas,azimuth,elevation,dark:prefs.dark,onError:failed})}catch{if(cv.isConnected)failed()}
}

