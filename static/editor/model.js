function initialModel(){
 return {camera:{az:(db[app].cam[0]+360)%360,el:db[app].cam[1],zoom:1},parts:engine.parts.map(info=>({id:current.source.hashes.model+':'+info.node+':'+info.primitive,x:0,y:0,z:0,rx:0,ry:0,rz:0,scale:1,rough:null,metallic:null,color:null,hidden:false})),light:1,shadow:1,lid:18}
}
function initModel(bin,v){
 isolated=null;
 let cv=document.createElement('canvas'),el=$('solidStage');el.replaceChildren(cv);software=false;
 const opts={azimuth:db[app].cam[0],elevation:db[app].cam[1],onCamera:c=>{if(!model)return;model.camera=c;syncCamera()},onPick:i=>{choose(i);Q('.layer.on',$('layers'))?.scrollIntoView({block:'nearest'})},onEnd:()=>{changed();preview()},onError:()=>{if(!cv.isConnected)return;fallback();renderModel();renderTop();toast('العارض يعمل الآن بالمعالج المركزي')}};
 function fallback(){software=true;cv=document.createElement('canvas');el.replaceChildren(cv);engine=soft3D(cv,bin,opts)}
 try{engine=create3D(cv,bin,opts)}catch{fallback()}
 cv.setAttribute('aria-label','اسحب لتدوير المجسّم أو انقر على جزء لتحريره');model=v||initialModel();renderModel()
}
let isolated=null;
function renderModel(){
 const parts=isolated===null?model.parts:model.parts.map((p,i)=>({...p,hidden:i!==isolated}));
 engine?.set({...model,parts,dark:bg==='night'});syncCamera()}
function syncCamera(){const c=model.camera;for(const k of ['az','el','zoom'])setFields(k,c[k]*(k==='zoom'?100:1));$('zm').textContent=Math.round(c.zoom*100)+'%'}
function setFields(id,value){
 for(const n of A('[data-f="'+id+'"]',prop)){
  if(document.activeElement!==n||n.type==='range')n.value=typeof value==='number'?fmt(value):value;
  if(n.type==='range')n.style.setProperty('--p',100*clamp((value-(+n.min))/(n.max-n.min),0,1)+'%')
 }
}
function syncBounds(){const b=bounds();for(const k of ['x','y','w','h','rot'])setFields(k,b[k])}
const names3={enclosure:'هيكل الجهاز',body:'الهيكل',key:'مفتاح',display:'الشاشة',sensor:'المستشعر',lcd:'شاشة العرض',receipt:'الإيصال',paper:'الورقة',slot:'الفتحة',plate:'لوح',drum:'أسطوانة',terminal:'جهاز الدفع',printer:'الطابعة',screen:'الشاشة',emv:'قارئ البطاقة',top:'الحافة العليا',ink:'الطباعة',nfc:'الدفع اللاسلكي',lid:'الغطاء',pot:'القدر',shape:'التكوين',mark:'العلامة',arm:'الذراع',case:'الصندوق',rim:'حافة',glass:'الزجاج',button:'زر',cap:'زر',line:'خط',link:'الحلقة',base:'القاعدة',card:'البطاقة',pin:'المحور',bezel:'إطار الشاشة',tube:'أنبوب',plane:'سطح',screenprint:'طباعة',block:'كتلة',handle:'المقبض',sphere:'كرة',cube:'كتلة',mesh:'جزء',contact:'تلامس',cylinder:'أسطوانة'};
function partName(i){
 let part=engine.parts[i],k=part?.name?.split(/[\s_.\d]/)[0].toLowerCase();
 let type=names3[k]||'جزء';return model.parts[i].name||type+' '+(i+1)
}
function togglePart(i){if(mode3){if(model.parts[i].locked)return;model.parts[i].hidden=!model.parts[i].hidden;renderModel()}else{let l=layer(i);if(l.dataset.lock)return;l.style.display=l.style.display==='none'?'':'none';if(l.dataset.kind==='cross')l.dataset.invisible=l.style.display;syncLinks()}changed();refresh()}
function layers(){
 const el=$('layers'),arr=mode3?engine.parts:vLayers().reverse();
 $('layerCap').innerHTML=icon(mode3?'Boxes':'Layers')+(mode3?'أجزاء المجسّم':'الطبقات')+' <span class="counter">'+arr.length+'</span>';
 $('plus').innerHTML=mode3?I('allparts','Eye','إظهار الكل'):I('manyMode','ListChecks','تحديد عدة طبقات','sm '+(multiMode?'on':''))+I('multi:all','CheckCheck','تحديد الكل','sm')+I('shape','Plus','إضافة طبقة');
 el.innerHTML=arr.map((l,i)=>{
 const id=mode3?i:l.dataset.l,name=mode3?partName(i):l.dataset.name,hidden=mode3?(isolated===null?model.parts[i].hidden:i!==isolated):l.style.display==='none',lock=mode3?model.parts[i].locked:l.dataset.lock;
 const thumb=mode3?`<i class="ball" style="background:${model.parts[i].color||l.color}"></i>`:`<img class="lchip" src="${layerThumb(l)}" alt="">`;
 return `<div class="layer ${(id===selected||(!mode3&&multiHas(id)))?'on':''} ${hidden?'off':''}" data-key="${id}" draggable="${!mode3&&!lock}" title="${esc(mode3?name+' • '+l.name+' / '+l.material:name)}"><button class="lmain" data-go="select:${id}">${thumb}<span>${esc(name)}</span></button>${I('lock:'+id,lock?'LockKeyhole':'LockKeyholeOpen',lock?'إلغاء القفل':'قفل الطبقة','sm '+(lock?'':'sub'))}${I('vis:'+id,hidden?'EyeOff':'Eye',hidden?'إظهار':'إخفاء','sm')}</div>`
 }).join('')
}
function layerThumb(l){
 const p=Q('defs',art)?.outerHTML||'',k=l.dataset.kind;let x=l.outerHTML;
 if(k==='amber-arrow'||k==='contact-shadows')x=Q('#columns',art)?.outerHTML.replace('id="columns"','id="columns" opacity=".08"')+x;
 return img(`<svg xmlns="${ns}" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 512 512">${p}${x}</svg>`)
}
let draggedId='';
$('layers').addEventListener('dragstart',e=>{if(mode3)return;draggedId=e.target.closest('[data-key]')?.dataset.key;e.dataTransfer.setData('text/plain',draggedId)});
$('layers').addEventListener('dragover',e=>{if(!draggedId)return;e.preventDefault();const t=e.target.closest('.layer');A('.drop').forEach(c=>c.classList.remove('drop'));t?.classList.add('drop')});
$('layers').addEventListener('drop',e=>{e.preventDefault();let to=layer(e.target.closest('.layer')?.dataset.key),from=layer(draggedId);if(!from||!to||from===to)return;const a=vLayers();a.indexOf(from)<a.indexOf(to)?to.after(from):to.before(from);draggedId='';mutate()});
$('layers').addEventListener('dragend',()=>{draggedId='';A('.drop').forEach(c=>c.classList.remove('drop'))});
function toolbar(){
 let tools=$('tools'),bar=$('contextbar');
 if(mode3){
  tools.innerHTML=I('cam:default','Box','الزاوية الأصلية')+sep+I('cam:front','Square','أمامي')+I('cam:side','PanelRight','جانبي')+I('cam:top','ArrowDownToLine','من أعلى')+I('cam:three','Axis3d','منظور مائل')+sep+I('hold','Bookmark','حفظ زاوية سريعة',model.held?'on':'');
  bar.innerHTML=I('isolate','Focus','عزل الجزء أو إظهار الكل')+B('tab:material','خامة الجزء','PaintBucket',tab==='material'?'on':'')+B('tab:transform','تحريك','Move3d',tab==='transform'?'on':'')+sep+B('tab:scene','المشهد','Orbit',tab==='scene'?'on':'');return
 }
 vectorTools()
}
function prop3(){
 const p=model.parts[selected],m=engine.parts[selected],camera=model.camera,c=p.color||m.color;
 if(tab==='scene'){
  return grp('زاوية المجسّم',`<div class="actions">${(boot.views?B('accountViews','ضبط الزاوية'):'')+B('defaultView','تعيين الافتراضي')+(model.defaultView?B('useDefault','عرض الافتراضي'):'')}</div>`+`<div class="grid4 poses">${[['front','أمام'],['side','جانب'],['top','أعلى'],['three','مائل']].map(([v,n])=>B('cam:'+v,n)).join('')}</div>`+range('az','الدوران',camera.az,0,360,.1,'°')+range('el','الارتفاع',camera.el,-89.38,89.38,.1,'°')+range('zoom','التقريب',camera.zoom*100,48,270,1,'%')+gap+`<div class="row">${B('hold',model.held?'تحديث الزاوية':'تثبيت الزاوية','Bookmark','outlined wide')}${model.held?I('recall','History','استعادة الزاوية المثبّتة'):''}</div>`+(model.held?`<div class="tiny" style="margin-top:6px">المثبّتة <bdi>${round(model.held.az)}° / ${round(model.held.el)}°</bdi></div>`:''),I('cam:default','RotateCcw','الزاوية الأصلية','sm'))+
  (engine.hasLid?grp('غطاء القدر',range('lid','الميل',model.lid,0,77,.5,'°')):'')+grp('إضاءة الاستوديو',range('light','السطوع',model.light*100,45,160,1,'%')+range('shadow','الظل',model.shadow*100,0,100,1,'%'))+
  grp('خلفية المعاينة',backgroundBtns())+`<div class="tip">${icon('MousePointer2')} اسحب لتدوير المشهد وانقر على أي جزء لتعديل خامته. يحفظ «حفظ باسم» المنظر الحالي مع النسخة.</div>`
 }
 const head=grp('',`<div class="spread"><div class="row"><i class="ball" style="background:${c}"></i><b class="name">${esc(partName(selected))}</b></div>${I('rename','Pencil','تسمية الجزء','sm')}</div><div dir="ltr" class="tiny truncate" style="margin-top:5px">${esc(m.name+' · '+m.material)}</div>`);
 if(p.locked)return head+grp('الجزء مقفل',B('lock:'+selected,'إلغاء القفل','LockKeyholeOpen'));
 if(tab==='transform')return head+grp('موضع الجزء',`<div dir="ltr" class="grid3">${['x','y','z'].map(k=>num(k,k.toUpperCase(),p[k],-125,125,.5)).join('')}</div>`+range('scale','الحجم',p.scale*100,10,300,1,'%')+range('x','أفقي',p.x,-125,125,.5,'%')+range('y','رأسي',p.y,-125,125,.5,'%')+range('z','العمق',p.z,-125,125,.5,'%'),I('partReset','RotateCcw','استعادة الجزء','sm'))+grp('تدوير حول المحاور',['rx','ry','rz'].map(k=>range(k,k[1].toUpperCase(),p[k],-180,180,1,'°')).join(''))+grp('',B('isolate','عزل الجزء أو عرض الكل','Focus','outlined wide'));
 return head+grp('لون الخامة',colorField('color',c)+palette(c.toLowerCase()),I('partReset','RotateCcw','استعادة خصائص الجزء','sm'))+grp('ملمس السطح',`<div class="grid3">${B('finish:matte','مطفي')+B('finish:gloss','لامع')+B('finish:metal','معدني')}</div>`+range('rough','الخشونة',(p.rough??m.rough)*100,0,100,1,'%')+range('metallic','المعدنية',(p.metallic??m.metallic)*100,0,100,1,'%')+gap+B('similar','تطبيق على الخامة المشتركة','Layers','outlined wide'))+
 grp('إجراءات الجزء',`<div class="grid2">${B('isolate',isolated===selected?'إنهاء العزل':'عزل','Focus')+B('vis:'+selected,p.hidden?'إظهار':'إخفاء',p.hidden?'Eye':'EyeOff')}</div>`)
}
function backgroundBtns(){return `<div class="grid3">${[['white','فاتحة'],['night','داكنة'],['clear','شفافة']].map(([k,t])=>B('back:'+k,t,'','textbtn '+(bg===k?'on':''))).join('')}</div>`}
function modelField(id,v){
 const p=model.parts[selected];
 if(['az','el','zoom'].includes(id))model.camera[id]=id==='zoom'?v/100:v;
 else if(id==='light'||id==='shadow')model[id]=v/100;
 else if(id==='lid')model.lid=v;
 else p[id]=['scale','metallic','rough'].includes(id)?v/100:v;
 renderModel()
}
function act3(action,x){
 const p=model.parts[selected];
 switch(action){
 case 'cam':{let pair={front:[0,0],side:[90,0],top:[0,89],three:[35,35],default:db[app].cam}[x];model.camera={az:(pair[0]+360)%360,el:pair[1],zoom:1};tab='scene';break}
 case 'hold':model.held=copy(model.camera);toast('ثُبّتت الزاوية في هذه المسودة');tab='scene';break;
 case 'recall':model.camera=copy(model.held);break;
 case 'allparts':isolated=null;model.parts.forEach(q=>{if(!q.locked)q.hidden=false});break;
 case 'isolate':isolated=isolated===selected?null:selected;break;
 case 'defaultView':model.defaultView=copy(model.camera);toast('عُيّنت زاوية معاينة النسخة');break;
 case 'useDefault':model.camera=copy(model.defaultView);break;
 case 'finish':{let v={gloss:[.09,.07],matte:[.87,0],metal:[.26,.94]}[x];p.rough=v[0];p.metallic=v[1];break}
 case 'similar':{let t=0;model.parts.forEach((q,i)=>{if(!q.locked&&engine.parts[selected].materialId===engine.parts[i].materialId){q.color=p.color;q.rough=p.rough;q.metallic=p.metallic;t++}});toast('تم تطبيق الخامة على '+t+' من الأجزاء');break}
 case 'partReset':model.parts[selected]=initialModel().parts[selected];break;
 default:return
 }
 renderModel();refresh();changed()
}
