function library(as3=mode3){
 pop('مكتبة الرموز',`<div class="librow"><label class="field search">${icon('Search')}<input id="query" type="search" placeholder="ابحث باسم التطبيق…" autocomplete="off"></label>${switches([['2','مسطّح'],['3','ثلاثي الأبعاد']],as3?'3':'2','filter')}${B('file','فتح SVG','FolderOpen','outlined')}</div><div class="spread mb"><p class="tiny">${as3?'اختر تطبيقًا ثم المجسّم الأصلي أو أحد البدائل.':'اختر تطبيقًا ثم النمط والرسم.'}</p><small id="total">74</small></div><div class="catalog" id="catalogTiles"></div>`,'large');
 const draw=()=>{
 const val=$('query').value.trim().toLowerCase().replace(/[أإآ]/g,'ا'),items=keys.filter(k=>(k+' '+db[k].n+' '+db[k].en).toLowerCase().replace(/[أإآ]/g,'ا').includes(val));
 $('total').textContent=items.length+' / '+keys.length;$('catalogTiles').innerHTML=items.map(k=>`<button class="opt ${k===app&&as3===mode3&&!customSVG?'on':''}" data-go="${as3?'variant3':'catalog'}:${k}"><img src="${esc(as3?db[k].thumb||db[k].icon:db[k].icon)}" alt=""><span>${esc(db[k].n)}</span></button>`).join('')||'<p>لا توجد نتائج</p>'};draw();$('query').oninput=draw
}
function currentURL(){return mode3?engine.snapshot():artURL()}
function compare(){
 let left=baseline;if(mode3){engine.set({...initialModel(),dark:bg==='night'});left=engine.snapshot();renderModel()}
 pop('مقارنة بالمصدر',`<div class="comparison">${[left,currentURL()].map((u,i)=>`<div><div class="frame ${bg}"><img src="${u}" alt=""></div><h3>${i?'بعد التعديل':'المصدر'}</h3></div>`).join('')}</div><p class="tiny">تُعرض النسخة الحالية إلى جوار التصميم الأصلي. ${mode3?'تستخدم صورة المصدر زاوية المصمّم وإضاءته المرجعية.':''}</p><div class="modactions">${B('save','حفظ باسم','Save','prime')+B('close','مواصلة التحرير','','outlined')}</div>`,'large')
}
function launcher(){
 let list=keys.slice(0,18);if(!list.includes(app)&&db[app])list[7]=app;
 pop('معاينة في واجهة التطبيقات',`<div class="spread mb"><span class="tiny">موضع الرمز المميّز هو نسخة العمل الحالية.</span><div class="row">${B('changeNight','الوضع','Moon','outlined')+B('changeTiles','خلفية','Square','outlined')}</div></div><div id="launch" class="${bg==='night'?'night':''}">${list.map(k=>`<div class="appicon ${k===app?'current':''}"><span><img src="${k===app?currentURL():mode3?db[k].thumb:esc(db[k].icons[style]||db[k].icon)}"></span><b>${esc(db[k].n)}</b></div>`).join('')}</div>`,'large');
}
function naming(kind){
 const save=kind==='save',name=save?(docName()+' · '+(docId?'نسخة':'تصميمي')):mode3?partName(selected):layer().dataset.name;
 pop(save?'حفظ باسم رمز جديد':'إعادة التسمية',`${save?`<div class="saveHead"><div class="frame ${bg}"><img src="${currentURL()}"></div><div><h3>${esc(customSVG?docName():db[app].n)}</h3><p class="tiny">${esc(designName())} · ${esc(customSVG?'SVG':styles[style])}</p>${mode3?`<p class="tiny">زاوية العرض الحالية <bdi>${round(model.camera.az)}° / ${round(model.camera.el)}°</bdi></p>`:''}</div></div>`:''}
 ${save&&!customSVG?'<label class="groupChoice">المجموعة الاختيارية<select class="entry" id="saveGroup"><option value="">بدون مجموعة</option></select></label>':''}<label><h4>${save?'اسم الرمز الجديد':'الاسم'}</h4><input class="entry" id="userName" maxlength="65" value="${esc(name.slice(0,65))}" autocomplete="off"></label>${save?`<label>ملاحظة المراجعة<textarea class="entry" id="note" maxlength="600"></textarea></label><p class="tiny">${esc(current.source.artworkId||'ملف شخصي')}</p>`:''}<p class="tiny" id="nameWarn">${save?'نسخة خاصة بحسابك في «رموزي».':''}</p><div class="modactions">${B(save?'confirmSave':'confirmRename',save?'حفظ النسخة':'تم','Check','prime')+B('close','إلغاء','','outlined')}</div>`,'small');
 if($('saveGroup'))fillGroups($('saveGroup'));
 $('userName').focus();$('userName').select();$('userName').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();confirmName(save)}}
}
function confirmName(save){
 const n=$('userName')?.value.trim();if(!n){$('nameWarn').textContent='أدخل اسمًا أولًا';return}
 if(save){
 return saveVersion(n);
 }else{
 if(mode3)model.parts[selected].name=n;else layer().dataset.name=n;modal.close();changed();layers();properties()
 }
}
function help(){pop('دليل المحرّر',`<div class="guide">
<h3>${icon('Layers')} تحرير الرسوم المسطّحة</h3><p>اختر تطبيقًا من المكتبة ثم اختر النمط وأحد الرسوم العشرين. حدّد الطبقة مباشرة أو من قائمتها. اسحب مربعات الإطار لتحجيمها والدائرة لتدويرها. اسحب اسم الطبقة لتغيير ترتيبها. اضغط مرتين على الشكل لتعديل المسار.</p>
<p>اختر «إضافة نقطة» ثم انقر على حافة المسار. استخدم أداة الثني لسحب المقطع مباشرة، أو حدّد نقطة واسحب مقابضها. يساعدك زر «تحريك طرفي الانحناء معًا» على نقل الزوايا المستديرة. اضغط Alt لتحريك نقطة بمفردها. اضغط بزر الماوس الأيمن على نقطة أو مقطع لرؤية الأوامر المتاحة. عند تعديل مستطيل أو دائرة تُحوَّل إلى مسار. انقر على شريط التدرّج لإضافة لون واسحب نقاطه. للمسارات المعقدة يمكن اختيار مساحة التعبئة والمسار من القوائم.</p>
<h3>${icon('Spline')} الرسم وتحديد الأجزاء</h3><p>في المبيعات، اختر طبقة السهم الزجاجي ثم «رأس السهم» لتحريكه مع حوافه. ستجد التدرجات تحت «حسب السطح». لتعديل عمود اسحب الدائرة داخل زاويته، أو اختر تحريرًا حرًّا لنقاطه.</p><p>حدّد عدة نقاط بإطار أو اضغط Shift عند النقر. يمكنك محاذاتها وتوزيعها من الخصائص. ولتحديد طبقات متعددة، استخدم Shift أو زر التحديد بجوار عنوان الطبقات.</p><p>مع قلم المنحنيات، انقر لإنشاء نقطة حادة واسحب لإنشاء منحنى. اضغط Enter لإنهاء المسار أو Shift مع Enter لإغلاقه. لإلغاء الأداة اضغط Esc.</p>
<h3>${icon('Box')} تحرير المجسّمات</h3><p>تضم المكتبة مجسّمات نحت المتاحة. اسحب المجسّم لتغيير زاوية النظر وانقر على جزء أو اختره من القائمة. عدّل خامته وحجمه وموقعه. جرّب غطاء القدر في شاشة المطبخ. «تثبيت الزاوية» يضع إشارة مرجعية داخل المسودة. «حفظ باسم» يحتفظ بالمنظر الحالي والخصائص معًا.</p>
<h3>${icon('Save')} المسودات والخصوصية</h3><p>تُحفظ مسوداتك الخاصة في حسابك بعد التعديل. راقب حالة الحفظ قبل المغادرة. بعد فتح رمز محفوظ يمكنك استعادة النسخة المحفوظة أو مواصلة المسودة.</p>
<p>اسحب ملف SVG وأفلته فوق اللوحة، أو الصق نص SVG بواسطة Ctrl مع V. يدعم الاستيراد الملفات حتى ٢٥٦ كيلوبايت وبعض خصائص التنسيق المباشرة. حوّل النصوص إلى مسارات قبل الفتح. لا يدعم الاستيراد الصور المضمّنة والمرشحات والأقنعة المعقّدة والمراجع الخارجية والأكواد التفاعلية. يقتصر تحرير المجسّمات على الملفات المدمجة وأجزائها وخاماتها.</p>
<h3>اختصارات لوحة المفاتيح</h3><div class="shortcuts">${[['V','التحديد'],['A','النقاط'],['+ / −','إضافة أو حذف نقطة'],['M','إطار تحديد'],['B','ثني مقطع'],['P','قلم المنحنيات'],['N / L','رسم حر أو خط'],['Ctrl A','تحديد الكل'],['Ctrl G','تجميع الطبقات'],['Ctrl Shift G','فك التجميع'],['H','تحريك اللوحة'],['R / O','مستطيل أو دائرة'],['Ctrl D','تكرار الطبقة'],['Ctrl Z / Y','تراجع وإعادة'],['Ctrl S','حفظ باسم'],['Space','تحريك مؤقت للوحة'],['0','ملاءمة'],['Delete','حذف المحدد']].map(([k,t])=>`<div class="spread"><span>${t}</span><kbd>${k}</kbd></div>`).join('')}</div>
<details><summary>التراخيص والمصادر</summary><pre id="legal"></pre></details></div>`);$('legal').textContent=$('credits').content.textContent}
function openFile(){
 const input=document.createElement('input');input.type='file';input.accept='.svg,image/svg+xml';
 input.onchange=()=>importLocal(input.files[0]);
 input.click()
}
function confirmBox(title,msg,go,btn){pop(title,`<p>${esc(msg)}</p><div class="modactions">${B(go,btn,'','prime')+B('close','إلغاء','','outlined')}</div>`,'small')}
function handle(key,el){
 const [k,x,y,z]=key.split(':');
 hidePop();if(busy)return;
 if(isDrawing()&&['pointer','hand','select','add','mode','node','resetYes','multi','lock'].includes(k))finishDrawing(true);
 if(k==='resetYes')clearMany();
 if(accountAction(k,x,y)||advancedCommand(k,x,el))return;
 switch(k){
 case 'close':return modal.close();
 case 'closePane':return pane();
 case 'right':case 'left':return pane(k);
 case 'filter':return library(x==='3');
 case 'library':return library();
 case 'catalog':return variant(x,targetVector(x).s);
 case 'load':return enter(x,y,z);
 case 'variant':return variant(x,y);
 case 'variants':return variant();
 case 'variant3':return variant(x,'naht');
 case 'flat':return mode3?switchMode(0):variant();
 case 'three':return mode3?variant():switchMode(1);
 case 'solid':return enter(x,'naht','n');
 case 'app':return mode3?enter(x,'naht','n'):enter(x);
 case 'undo':return undo();
 case 'redo':return undo(true);
 case 'launcher':return launcher();
 case 'changeNight':return $('launch').classList.toggle('night');
 case 'changeTiles':return $('launch').classList.toggle('bare');
 case 'compare':return compare();
 case 'theme':return setTheme(!document.documentElement.classList.contains('dark'));
 case 'save':case 'rename':return naming(k);
 case 'confirmSave':return confirmName(true);
 case 'confirmRename':return confirmName(false);
 case 'mine':return libraryMine();
 case 'reset':return confirmBox('استعادة المصدر','سيعود الرمز إلى شكله الأصلي. يمكنك التراجع عن هذه الخطوة.','resetYes','استعادة');
 case 'resetYes':modal.close();tool='pointer';if(mode3){model=initialModel();renderModel()}else initVector();changed();refresh();return;
 case 'file':return openFile();
 case 'help':return help();
 case 'snap':snap=!snap;$('snap').classList.toggle('on',snap);return properties();
 case 'grid':$('gridlines').hidden=!$('gridlines').hidden;$('grid').classList.toggle('on',!$('gridlines').hidden);return properties();
 case 'bg':return popup(el,backgroundBtns());
 case 'back':boardBG(x);properties();preview();return;
 case 'plus':case 'minus':case 'fit':return resizeZoom(k==='plus'?1.2:k==='minus'?1/1.2:0);
 case 'select':choose(x);return;
 case 'vis':return togglePart(x);
 case 'lock':if(mode3)model.parts[x].locked=!model.parts[x].locked;else{const l=layer(x);if(l.dataset.lock)delete l.dataset.lock;else l.dataset.lock='1';if(selected===x)tool='pointer'}changed();refresh();return;
 case 'shape':return popup(el,[['rect','مستطيل','Square'],['ellipse','دائرة','Circle'],['triangle','مثلث','Triangle'],['star','نجمة','Star'],['diamond','مُعيّن','Diamond']].map(([id,n,i])=>B('add:'+id,n,i,'')).join(''));
 case 'sw':return applyPreset(x,y);
 case 'tab':flipTab(x);toolbar();if(el?.closest('#contextbar')&&innerWidth<=960)pane('left');return;
 default:if(mode3)act3(k,x);else actFlat(k,x)
 }
}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-go]');if(!b){if(!e.target.closest('#popup'))hidePop();return}
 if(b.dataset.go.startsWith('select:')){fillIndex=0;currentPath=0;if(!mode3&&(multiMode||e.shiftKey||e.ctrlKey||e.metaKey)){if(isDrawing())finishDrawing(true);multiToggle(b.dataset.go.split(':')[1]);return}}
 handle(b.dataset.go,b)
});
document.addEventListener('keydown',e=>{
 if(modal.open||busy||e.target.closest('input,select,textarea,[contenteditable]'))return;
 const k=e.key.toLowerCase(),ctrl=e.ctrlKey||e.metaKey;
 if(isDrawing()&&(k==='escape'||k==='enter'||k==='delete'||k==='backspace'||ctrl&&k==='z')){e.preventDefault();if(k==='escape'||k==='enter')finishDrawing(k==='escape',e.shiftKey);else undoDrawingPoint();return}
 if(k==='escape'){if(!$('popup').hidden){hidePop();return}pane();hidePop();if(!mode3){if(tool==='node'&&nodeSub!=='move')modeNode('move');else if(tool!=='pointer')handle('pointer');else choose('')}return}
 if(ctrl&&!mode3&&['a','g'].includes(k)){e.preventDefault();handle(k==='a'?(tool==='node'?'nodeAct:all':'multi:all'):e.shiftKey?'multi:ungroup':'multi:group');return}
 if(ctrl){
 if(!['s','z','y','d'].includes(k))return;e.preventDefault();
 if(k==='s')naming('save');else if(k==='d'){if(!mode3)handle('duplicate')}else undo(k==='y'||e.shiftKey);return
 }
 if(k==='0'){resizeZoom(0);return}if(mode3)return;
 if(k.startsWith('arrow')&&layer()&&!layer().dataset.lock){
 e.preventDefault();let n=e.shiftKey?10:1,x=k==='arrowleft'?-n:k==='arrowright'?n:0,y=k==='arrowup'?-n:k==='arrowdown'?n:0;
 if(tool==='node')nudgeActual(x,y);else if(manyActive())manyNudge(x,y);else{moveL(linked(layer()),x,y);mutate()}return
 }
 let act={v:'pointer',a:'mode:move',m:'mode:marquee',b:'mode:bend',p:'pen',n:'pencil',l:'line','+':'mode:add','=':'mode:add','-':'mode:remove',r:'add:rect',o:'add:ellipse',h:'hand',delete:tool==='node'?'removeNode':'delete',backspace:tool==='node'?'removeNode':'delete'}[k];
 if(act){e.preventDefault();handle(act)}
});
