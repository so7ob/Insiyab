// A multiple selection is a set of layer IDs; no extra SVG wrapper changes the
// coordinate space or the original stacking of linked paints and clip paths.
const chosenMany=new Set();
let manyBatch=false;
function clearMany(){chosenMany.clear()}
function manyEligible(l){
 return !!l&&!l.dataset.lock&&l.dataset.kind!=='contact-shadows'&&l.style.display!=='none'&&l.getAttribute('visibility')!=='hidden'
}
function manyTarget(l){
 if(!manyEligible(l))return null;
 const t=linked(l);
 return manyEligible(t)&&t.dataset.kind!=='cross'?t:null
}
function multiHas(id){
 if(!chosenMany.size||mode3)return false;
 const t=manyTarget(layer(id));return !!t&&chosenMany.has(t.dataset.l)
}
function manyLayers(){
 if(mode3||!chosenMany.size)return [];
 const list=vLayers().filter(l=>chosenMany.has(l.dataset.l)&&manyEligible(l)&&l.dataset.kind!=='cross');
 if(list.length!==chosenMany.size){
  clearMany();for(const l of list)chosenMany.add(l.dataset.l);
  if(!chosenMany.has(selected))selected=list.at(-1)?.dataset.l||'';
  if(list.length<2)clearMany()
 }
 return list
}
function manyActive(){return !mode3&&tool==='pointer'&&chosenMany.size>1&&manyLayers().length>1&&chosenMany.has(selected)}
function manySelect(ls,id){
 clearMany();
 for(const l of ls){const t=manyTarget(l);if(t)chosenMany.add(t.dataset.l)}
 selected=chosenMany.has(id)?id:[...chosenMany].at(-1)||'';
 if(chosenMany.size<2)clearMany();
 tab='props';tool='pointer';currentPath=0;fillIndex=0;stopIndex=0;gradientKey='';
 prop.scrollTop=0;
 refresh()
}
function multiUseGroup(id){
 if(mode3||!id||manyBatch)return false;
 const l=manyTarget(layer(id)),g=l?.dataset?.selectionGroup;
 if(!g)return false;
 const list=vLayers().filter(n=>n.dataset.selectionGroup===g&&manyEligible(n));
 if(list.length<2)return false;
 manySelect(list,l.dataset.l);
 return true
}
function multiToggle(id){
 if(mode3)return false;
 const t=manyTarget(layer(id));
 if(!t){toast('اختر طبقة ظاهرة وغير مقفلة');return false}
 const list=manyActive()?manyLayers():[manyTarget(layer())].filter(Boolean);
 let i=list.indexOf(t);
 if(i<0)list.push(t);
 else if(list.length>1)list.splice(i,1);
 manySelect(list,list.at(-1)?.dataset.l);return true
}
function multiBounds(ls=manyLayers()){
 if(!ls.length)return {x:0,y:0,w:0,h:0,cx:0,cy:0,rot:0};
 const boxes=ls.map(l=>bounds(l)),x=Math.min(...boxes.map(b=>b.x)),y=Math.min(...boxes.map(b=>b.y)),w=Math.max(...boxes.map(b=>b.x+b.w))-x,h=Math.max(...boxes.map(b=>b.y+b.h))-y;
 return {x,y,w,h,cx:x+w/2,cy:y+h/2,rot:0}
}
function multiDragStart(){return manyLayers().map(l=>({l,m:getMat(l)}))}
function multiDragMove(payload,x,y){
 if(!Array.isArray(payload)||!Number.isFinite(x)||!Number.isFinite(y))return;
 const t=mat().translate(x,y);
 for(const {l,m} of payload)if(manyEligible(l))setMat(l,t.multiply(m));
 manyReadout()
}
function manyNudge(x,y){
 if(!manyActive())return;
 multiDragMove(multiDragStart(),x,y);
 mutate()
}
function paintMany(){
 if(!manyActive())return;
 const u=unit(),ls=manyLayers(),b=multiBounds(ls),ink='#7853e6';
 const g=svgEl('g',{'pointer-events':'none',fill:'none',stroke:ink,'stroke-width':1.15*u,'aria-hidden':'true'},sel);
 for(const l of ls){
  const box=bounds(l);
  svgEl('rect',{x:box.x,y:box.y,width:box.w,height:box.h,'stroke-dasharray':(u*5)+' '+(u*3),'stroke-opacity':.9},g)
 }
 svgEl('rect',{x:b.x-3*u,y:b.y-3*u,width:b.w+6*u,height:b.h+6*u,rx:3*u,'stroke-width':1.4*u},g)
}
function manyText(b){return `X ${fmt(b.x)} · Y ${fmt(b.y)}  |  ${fmt(b.w)} × ${fmt(b.h)}`}
function manyReadout(){const n=$('multiSize');if(n)n.textContent=manyText(multiBounds())}
function multiInspect(){
 const ls=manyLayers(),b=multiBounds(ls),hasGroup=ls.some(l=>l.dataset.selectionGroup),same=hasGroup&&ls[0]?.dataset.selectionGroup&&ls.every(l=>l.dataset.selectionGroup===ls[0].dataset.selectionGroup);
 const btn=(k,txt,ico='',cl='textbtn')=>B('multi:'+k,txt,ico,cl),btnI=(k,i,t)=>icon(i)?I('multi:'+k,i,t):B('multi:'+k,t,'','txt');
 const aligns=[['l','AlignStartVertical','محاذاة إلى اليسار'],['cx','AlignCenterVertical','توسيط أفقي'],['r','AlignEndVertical','محاذاة إلى اليمين'],['t','AlignStartHorizontal','محاذاة إلى الأعلى'],['cy','AlignCenterHorizontal','توسيط رأسي'],['b','AlignEndHorizontal','محاذاة إلى الأسفل']];
 return grp('تحديد متعدد',`<div class="spread"><b>${ls.length} طبقات</b>${btn('all','تحديد الكل','','txt')}</div><div class="tiny" id="multiSize" dir="ltr">${manyText(b)}</div>`+gap+`<div class="grid2">${same?btn('ungroup','فك التجميع','Ungroup'):btn('group','تجميع','Group') }${btn('edit','تحرير واحدة','Pencil')}</div>`,btnI('clear','CircleX','إلغاء التحديد'))+
 grp('محاذاة الطبقات',`<div class="row align">${aligns.map(([k,i,t],j)=>(j===3?sep:'')+btnI(k,i,t)).join('')}</div>`+btn('center','توسيط في لوحة الرسم','Scan','outlined wide')+(ls.length>=3?gap+`<div class="grid2">${btn('distx','توزيع أفقي')+btn('disty','توزيع رأسي')}</div>`:'')+`<p class="tiny" style="margin-top:8px">${ls.length>=3?'يوحّد التوزيع الفراغ بين الطبقات مع تثبيت الطرفين.':'حدّد ثلاث طبقات لعرض خيارات التوزيع.'}</p>`)+
 grp('تحويل مشترك',`<div class="grid2" dir="ltr">${btn('smaller','÷ 1.1','ZoomOut')+btn('larger','× 1.1','ZoomIn')+btn('ccw','−15°','RotateCcw')+btn('cw','+15°','RotateCw')}</div>`+gap+`<div class="grid2">${btn('flipx','عكس أفقي','FlipHorizontal2')+btn('flipy','عكس رأسي','FlipVertical2')}</div>`)+
 grp('إزاحة بكسل واحد',`<div class="row align">${btnI('left','ArrowLeft','يسار')+btnI('right','ArrowRight','يمين')+btnI('up','ArrowUp','أعلى')+btnI('down','ArrowDown','أسفل')}</div><div class="grid2">${btn('duplicate','تكرار','Copy')+btn('delete','حذف','Trash2','textbtn danger')}</div>`)+
 '<div class="tip">لإضافة طبقة أو استبعادها اضغط Shift مع النقر عليها. بعد التجميع، يكفي النقر على أي عنصر لإعادة تحديد المجموعة.</div>'
}
function manyReorder(ls,up){
 let moved=false;
 for(const l of (up?[...ls].reverse():ls)){
  const other=up?l.nextElementSibling:l.previousElementSibling;
  if(!other?.dataset.l||!manyEligible(other)||ls.includes(other)||other.dataset.kind==='cross')continue;
  up?other.after(l):other.before(l);moved=true
 }
 if(!moved)toast('لا يمكن نقل الطبقات أبعد من موضعها الحالي')
}
function manyDuplicate(ls){
 const before=state(),old=selected,ids=[],groupNames=new Map();
 manyBatch=true;
 try{
  for(const l of ls){
   selected=l.dataset.l;
   duplicate();
   const clone=layer();
   if(!clone||clone===l)throw Error('copy');
   setMat(clone,mat().translate(16,16).multiply(getMat(l)));
   const group=l.dataset.selectionGroup;
   if(group){
    if(!groupNames.has(group))groupNames.set(group,uid());
    clone.dataset.selectionGroup=groupNames.get(group)
   }
   ids.push(clone)
  }
 }catch(e){
  selected=old;restore(before);toast('تعذّر تكرار التحديد كاملًا');return
 }finally{manyBatch=false}
 syncLinks();manySelect(ids);changed()
}
function manyAction(cmd){
 if(mode3||manyBatch)return;
 if(cmd==='all'){
  const list=vLayers().filter(l=>manyEligible(l)&&l.dataset.kind!=='cross');
  if(!list.length)return toast('لا توجد طبقات ظاهرة ومتاحة');
  return manySelect(list,selected)
 }
 if(cmd==='clear')return manySelect([]);
 if(!manyActive())return;
 const ls=manyLayers(),b=multiBounds(ls);
 if(cmd==='edit')return manySelect([layer()]);
 if(cmd==='duplicate')return manyDuplicate(ls);
 if(cmd==='delete'){
  manyBatch=true;
  try{for(const l of ls)if(l.isConnected&&manyEligible(l)){selected=l.dataset.l;removeLayer()}}
  finally{manyBatch=false;clearMany()}
  resolveSelected();mutate();return
 }
 if(cmd==='raise'||cmd==='lower'){manyReorder(ls,cmd==='raise');mutate();return}
 if(cmd==='group'||cmd==='ungroup'){
  const g=uid();
  for(const l of ls){if(cmd==='group')l.dataset.selectionGroup=g;else delete l.dataset.selectionGroup}
  const all=vLayers();
  for(const l of all)if(l.dataset.selectionGroup&&!all.some(other=>other!==l&&other.dataset.selectionGroup===l.dataset.selectionGroup))delete l.dataset.selectionGroup;
  mutate();toast(cmd==='group'?'جُمعت الطبقات مع الاحتفاظ بترتيبها':'فُكّ تجميع الطبقات');return
 }
 const shift={left:[-1,0],right:[1,0],up:[0,-1],down:[0,1],center:[256-b.cx,256-b.cy]}[cmd];
 if(shift)return manyNudge(...shift);
 if(['l','r','cx','t','b','cy'].includes(cmd)){
  const boxes=ls.map(l=>bounds(l));
  ls.forEach((l,i)=>{
   const p=boxes[i];
   const x=({l:b.x-p.x,r:b.x+b.w-p.x-p.w,cx:b.cx-p.cx})[cmd]||0,y=({t:b.y-p.y,b:b.y+b.h-p.y-p.h,cy:b.cy-p.cy})[cmd]||0;
   if(Math.abs(x)+Math.abs(y)>1e-6)moveL(l,x,y)
  })
 }else if(cmd==='distx'||cmd==='disty'){
  if(ls.length<3)return toast('حدّد ثلاث طبقات على الأقل');
  const h=cmd==='distx',pos=h?'x':'y',sz=h?'w':'h',
   entries=ls.map(l=>({l,b:bounds(l)})).sort((l,r)=>l.b[pos]-r.b[pos]);
  const a=entries[0].b,z=entries.at(-1).b,spacing=(z[pos]+z[sz]-a[pos]-entries.reduce((n,q)=>n+q.b[sz],0))/(entries.length-1);
  let cursor=a[pos]+a[sz]+spacing;
  for(const {l,b:p} of entries.slice(1,-1)){const d=cursor-p[pos];moveL(l,h?d:0,h?0:d);cursor+=p[sz]+spacing}
 }else{
  const m={larger:mat().scale(1.1),smaller:mat().scale(1/1.1),cw:mat().rotate(15),ccw:mat().rotate(-15),flipx:mat().scale(-1,1),flipy:mat().scale(1,-1)}[cmd];
  if(!m)return;
  if((cmd==='larger'&&Math.max(b.w,b.h)>3000)||(cmd==='smaller'&&Math.min(b.w,b.h)<1))return toast('بلغ التحديد حدّ التحجيم');
  const tr=around(b.cx,b.cy,m);
  ls.forEach(l=>setMat(l,tr.multiply(getMat(l))))
 }
 mutate()
}
