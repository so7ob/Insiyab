const scheme=()=>{
 const night=prefs.dark;
 document.documentElement.dataset.mode=night?'dark':'light';
 document.querySelector('meta[name=color-scheme]').content=night?'dark':'light';
 const b=$('modeBtn');
 b.setAttribute('aria-label',night?'التبديل إلى الوضع الفاتح':'التبديل إلى الوضع الداكن');
 b.title=b.getAttribute('aria-label');b.setAttribute('aria-pressed',night);
};
Object.assign(paths,{find:'M18 10A8 8 0 1 1 2 10A8 8 0 1 1 18 10M16 16L22 22',cube:'M2.5 6.5L12 1.5L21.5 6.5V17.5L12 22.5L2.5 17.5ZM2.5 6.5L12 11.8L21.5 6.5M12 11.8V22',minus:'M5 12H19',next:'M14 5L7 12L14 19',flip:'M17 4L21 8L17 12M21 8H7A4 4 0 0 0 7 16H18M7 12L3 16L7 20'});
const normalizeQuery=s=>(s||'').toLowerCase().normalize('NFKD').replace(/[\u064B-\u065F\u0640\s\-\u200c]/g,'').replace(/ة/g,'ه').replace(/ى/g,'ي');
const alias={8:'CRM',14:'POS الكاشير نقاط البيع',15:'KDS مطبخ',19:'ESG',38:'Barcode باركود',57:'واتس اب',59:'IoT',13:'AI',4:'حجز',65:'FSM',74:'مطعم'};
function controls(available){
 if(runoff&&!available)return '';
 return `<div class="controlsStick"><div class="familyTools wrap">
 ${runoff?'':`<div class="familyList" role="group" aria-label="نمط رموز التطبيقات">
 ${visibleStyles.map(style=>`<button class="familyBtn" data-do="theme" data-val="${style}" aria-pressed="${!personalPreviewActive&&prefs.theme===style}" aria-label="${styleNames[style]}" title="${styleNames[style]}${boot.editions?.[style]?' · إصدار '+num(boot.editions[style]):''} · ${styles[style][1]}">${mark(original(referenceApp,style),'data-thumb')}<span>${styleNames[style]}</span></button>`).join('')}
 </div>`}${available?personalTab():''}</div></div>`
}
function home(reveal=false,keep=false,message=''){
 if(reveal&&!navigating&&route==='vote'&&history.state?.fromGrid&&history.state.scope===previewKey){
  returnMessage=message;history.back();return
 }
 const y=window.scrollY,classic=engine(prefs.theme)==='classic',n=mine().length;
 const available=eligibleApps.some(a=>personalChoice(a.id));
 if(!available&&personalPreviewActive){personalPreviewActive=false;rememberPreview()}
 const familyScroll=main.querySelector('.familyList')?.scrollLeft;
 header('home');scheme();draft=selection=null;
 const edits=eligibleApps.filter(a=>unfinished(a.id)&&saved(a.id)).length;
 const drafts=eligibleApps.filter(a=>unfinished(a.id)&&!saved(a.id)).length;
 $('roundProgress').innerHTML=`<div><b>${num(n)}</b> محفوظة من ${num(totalApps)} · ${num(totalApps-n)} متبقية${drafts?' منها '+num(drafts)+' مسودة':''}${edits?' · '+num(edits)+' مسودة تعديل':''}</div><progress max="${totalApps}" value="${n}" aria-label="تقدّم التصويت"></progress>`;
 main.innerHTML=controls(available)+`<div class="launch ${classic?'classicLaunch':''}">
 <div class="topNote">
 <div class="searchBar">${ui('find')}<input id="search" type="search" value="${E(term)}" placeholder="ابحث عن تطبيق" aria-label="ابحث عن تطبيق" autocomplete="off"></div>
 <select id="status" aria-label="حالة التصويت"><option value="all">كل التطبيقات</option><option value="pending">المتبقي (${num(totalApps-n)})</option><option value="draft">مسودات (${num(eligibleApps.filter(a=>unfinished(a.id)).length)})</option><option value="saved">المحفوظ (${num(n)})</option></select>
 <div class="launchActions">${n&&!personalPreviewActive?`<div class="switch" role="group" aria-label="عرض الرموز المحفوظة"><button data-do="mine" aria-pressed="${!prefs.original}">مع اختياراتي</button><button data-do="original" aria-pressed="${prefs.original}" title="رموز النمط المعروض">أصول النمط</button></div>`:''}${personalPreviewActive?`<button class="primary saveSet" data-do="saveSelection">حفظ كمجموعة</button>`:''}${comparisonButton()}${classic?orderButton():''}</div>
 </div>
 ${personalPreviewActive?'<p class="previewHint">الرمادي يعني غياب اختيار محفوظ أو رسم محدد صراحةً في مسودة هذه الجلسة. حفظ المجموعة لا يغيّر التصويت.</p>':''}
 <div class="apps ${!classic&&prefs.tiles?'boxed':'bare'}" data-family="${prefs.theme}" id="launchGrid"></div>
 <div class="foot"><button class="text" data-do="help">طريقة التصويت</button><button class="text" data-do="credits">مصادر الرموز</button><span>انسياب &nbsp; · &nbsp; ٤٫٤</span></div></div>`;
 const familiesBar=main.querySelector('.familyList');
 if(familiesBar&&familyScroll!=null)familiesBar.scrollLeft=familyScroll;
 $('status').value=filter;grid();resumeButton();
 if(keep||reveal)window.scrollTo(0,keep?y:homeY);
 if(reveal){
  const tiles=query('#launchGrid .app');
  const b=tiles.find(t=>+t.dataset.index===activeId)||tiles[Math.min(Math.max(0,gridPosition),tiles.length-1)]||main.querySelector('.none button');
  if(b){
   b.focus({preventScroll:true});
   const dim=b.getBoundingClientRect();if(dim.top<(main.querySelector('.controlsStick')?.getBoundingClientRect().bottom||document.querySelector('.page-toolbar').offsetHeight)+4||dim.bottom>innerHeight-20)b.scrollIntoView({block:'center'});
   b.classList.add('reveal')
  }
 }
 rememberGrid(reveal?activeId:0);
 if(message)notify(message)
}
function matchesSearch(a,q){
 return !q||[a.ar,a.full,a.en,a.slug,a.group,alias[a.id]||''].some(x=>normalizeQuery(x).includes(q))
}
function grid(){
 const classic=engine(prefs.theme)==='classic',idList=classic&&prefs.legacyOrder?[...oldOrder,...apps.map(a=>a.id).filter(n=>!oldOrder.includes(n))]:apps.map(a=>a.id);
 const q=normalizeQuery(term),rec=new Map(mine().map(r=>[r.appId,r]));
 const ix=idList.filter(n=>{
   if(runoff&&!boot.shortlist[n]||filter==='draft'&&!unfinished(n))return false;const a=appData(n);if((filter==='pending'&&rec.has(n))||(filter==='saved'&&!rec.has(n)))return false;
   return matchesSearch(a,q)
 });
 $('launchGrid').innerHTML=ix.length?ix.map(n=>{
 const a=appData(n),v=rec.get(n);
 const c=personalPreviewActive?personalChoice(n):
   v&&!prefs.original?v.choice:runoff?boot.shortlist[n][0]:original(n,prefs.theme);
 const s=c?.style,old=c&&engine(s)==='classic';
 const ratio=c?.ref?a.size[sourceKey(a,s)]||1.15:1.15;
 const ratioWidth=Math.min(1,ratio*(s==='odoo'?.71:.729));
 const view=personalPreviewActive&&explicitDrafts.has(n)&&isOpen?unfinished(n)?.viewVote?.view:personalPreviewActive||!prefs.original?v?.viewVote?.view:null;
 const tile=c?mark(c,'class="familyIcon family-'+s+'" style="--fit:'+(old?'100%':(ratioWidth*100).toFixed(2)+'%')+'"',null,view):neutralMark(n);
 const showDraft=unfinished(n)&&!(locked&&personalPreviewActive);
 const label=c?styleNames[s]+(personalPreviewActive&&explicitDrafts.has(n)?' · مسودة':''):'لم تختر رمزًا';
 const note=a.ar+' · '+label+(showDraft?(v?' · مسودة تعديل':' · مسودة'):'')+' · '+(v?'تعديل التصويت':'افتح التصويت')+(c?.ref?' · '+sourceHint(n,s):'');
 return `<button data-do="app" data-index="${n}" aria-keyshortcuts="Control+Enter Meta+Enter" class="app ${v?'recorded':''}" title="${note} · Ctrl + نقرة للمقارنة" aria-label="${note}"><span class="tile${old?' intrinsic':''}">${tile}${showDraft?'<span class="draftDot" title="مسودة"></span>':''}${v?`<span class="recordBadge">${ui('check')}</span>`:''}</span><span class="appLabel">${a.ar}</span></button>`
 }).join(''):`<div class="none"><b>${filter==='pending'&&eligibleApps.some(a=>matchesSearch(a,q))?(q?'أكملت التصويت للتطبيقات المطابقة':'أكملت التصويت لكل التطبيقات'):'لا توجد تطبيقات مطابقة'}</b><button class="text" data-do="resetFilters">عرض الكل</button></div>`;
 paint(main)
}
function help(){
 show('help','طريقة التصويت',`<ol class="guide">
 <li><b>اختر نمطًا وتطبيقًا</b><p>بدّل بين الأنماط فوق الشبكة. افتح أي تطبيق لتقييمه. إذا توفّر مجسّم للتطبيق، يمكنك تدويره من بطاقة التصويت.</p></li>
 <li><b>اختر الفكرة والرسم</b><p>تحت كل فكرة تظهر الرسوم المتاحة. ${apps.some(a=>a.artwork)?'تجد الأصل في «أيقونة النمط» وبدائله في «الأفكار والرموز». ':hasOfficial?'في تطبيقات أودو يفتح الرمز الأول أصل أودو الجديد. ':''}في التطبيقات المضافة يعرض الرمز الأول أصل النمط الذي اخترته.</p></li>
 <li><b>اضبط المظهر</b><p>اضغط على عنوان شريط النمط أو الألوان لعرض الخيارات بحجم أكبر. عند تبديل النمط من رمزه الأصلي ينتقل التحديد إلى أصل النمط الجديد. يمكنك تغيير الألوان أو كتابة قيمها يدويًا.</p></li>
 <li><b>قيّم واحفظ</b><p>قيّم كل بند بنجمة إلى خمس. اضغط على النجمة نفسها لإلغاء الدرجة. تُحفظ تقييمات البدائل أيضًا، وتبقى البنود المتروكة دون درجة. سيظهر اختيارك بعد الحفظ في الشاشة الرئيسية.</p></li>
 <li><b>معاينة رموزك فقط</b><p>بعد اختيار رمز، اضغط تبويب «اختياراتي فقط» بجوار الأنماط. تبقى التطبيقات الأخرى ظاهرة بالرمادي. اضغط التبويب مجددًا للعودة. تظل المقارنة مرتبطة بآخر تصويت محفوظ.</p></li>
 <li><b>قارن الرمزين</b><p>اضغط <bdi>Ctrl</bdi> أثناء النقر على رمز التطبيق، أو <bdi>⌘</bdi> على ماك. يمكنك أيضًا الضغط على «مقارنة» ثم اختيار التطبيق. تعرض النافذة أصل النمط المعروض واختيارك المحفوظ في هذه الجولة. بدّل الحجم لمراجعة التفاصيل. اضغط <bdi>Esc</bdi> أو زر الإغلاق للعودة.</p></li>
 </ol><p class="small">يُحفظ تعديلك تلقائيًا كمسودة خاصة. اضغط «حفظ» لإدخاله في النتائج. لا تغيّر المسودة تصويتك السابق.</p>${boot.admin?`<p class="small">للعمل دون اتصال، يمكنك استخدام النموذج السابق بالأنماط الثمانية الأصلية. تُرفع بطاقاته من شاشة النتائج بواسطة المدير، ولا يتضمن تغييرات الجولة أو بيانات حسابك.</p><div class="dialogActions"><a class="offlineLink" href="/offline/" download>تنزيل نموذج V3 فارغ</a>`:'<div class="dialogActions">'}<button class="primary" data-do="close">تم</button></div>`)
}
function credits(){
 const engines=new Set(visibleStyles.map(engine));
 show('credits','مصادر الرموز',`<div class="credits">${apps.some(a=>a.customApp||Object.keys(a.extras||{}).length)?'<h3>الرموز المرفوعة</h3><p>أضافت إدارة الجولة هذه الرموز. يشير اسم النمط إلى طريقة عرضها، وقد يختلف ملف الرسم من نمط إلى آخر.</p>':''}${engines.has('odoo')?`<h3>أودو الجديد</h3><p>أخذنا ٦٣ رمزًا من ملف أودو ٢٠ المرفق، وتسعة من موارد أودو العامة. صمّمنا الملاحظات والتجميع بما يلائم النمط الحديث.</p>`:''}
 ${engines.has('classic')?`<h3>أودو القديم</h3><p>جاءت ٥٣ أيقونة من صور الواجهة السابقة وأربع من موارد أودو ١٦. أُكملت ١٧ أيقونة بأسلوب الظل الطويل. تظهر صفة كل أصل في بطاقة التطبيق.</p>`:''}
 <h3>مجموعات التصميم</h3><p>تعرض هذه الجولة ${visibleStyles.map(s=>styleNames[s]).join('، ')}. رُبط كل أصل بأقرب فكرة في بطاقة التطبيق. تتضمّن البدائل رسومات نقطة البيع السابقة وأشكالًا من مكتبة Lucide بمعالجات لونية ومجسّمة.${apps.some(hasOrbit)?' تتوفر خاصية التدوير لمجسّمات نَحْت الأصلية بألوانها المعتمدة.':''}</p>
 ${engines.has('naht')?`<h3>مجسّم قدر المطبخ</h3><p><a href="https://sketchfab.com/3d-models/le-creuset-style-dish-8877fc9e7fea4c4d91cc80fae457fd45" target="_blank" rel="noopener noreferrer">Le Creuset Style Dish</a> من phillips.kieran بترخيص <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a>. عُدّل الحجم وميل الغطاء ولون الطلاء والإضاءة.</p>`:''}</div>`)
}

