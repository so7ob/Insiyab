const svgEl=(tag,attrs={},p)=>{const n=document.createElementNS(ns,tag);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,v);if(p)p.append(n);return n},vLayers=()=>A('[data-l]',art),layer=(id=selected)=>vLayers().find(x=>x.dataset.l===id),kid=(p,id)=>A('[id]',p).find(x=>x.id===id),isSale=()=>app==='sales'&&slot==='n'&&style==='v1'&&!customSVG&&source.includes('ribbon-contour');
const mat=s=>new DOMMatrix(s||undefined),strM=m=>`matrix(${[m.a,m.b,m.c,m.d,m.e,m.f].join(',')})`,setMat=(l,m)=>l.setAttribute('transform',strM(m)),getMat=l=>mat(l.getAttribute('transform')),around=(x,y,m)=>mat().translate(x,y).multiply(m).translate(-x,-y);
const urlKey=s=>s?.match(/^url\(["']?#([^"')]+)["']?\)$/)?.[1];
const addWrap=(node,name,m=mat(),parent=art)=>{const l=svgEl('g',{'data-l':uid(),'data-name':name,transform:strM(m)},parent);l.append(node);return l};
let currentPath=0,penPoints=[],drawPreview=null;
function initVector(){
 art.replaceChildren();const s=new DOMParser().parseFromString(source,'image/svg+xml').documentElement;
 const [x,y,w,h]=(s.getAttribute('viewBox')||'0 0 100 100').split(/[\s,]+/).map(Number),k=448/Math.max(w,h),m=mat().translate(256,256).scale(k).translate(-x-w/2,-y-h/2);
 if(customSVG)return initImportLayers(s,m);
 if(current.source.revisionSource&&!raster&&Q('[data-l]',s)){
  art.replaceChildren(...Array.from(s.children));selected=vLayers().at(-1)?.dataset.l||'';return
 }
 const parts=[...s.children].filter(n=>!['title','defs','desc','metadata'].includes(n.localName));
 for(let d of A('defs',s))if(d.parentElement===s)art.append(d);
 if(!Q('defs',art))svgEl('defs',{},art);
 let labels=pack.labels[style+'/'+slot]||[],ix=0;
 while(parts.length===1&&parts[0].localName==='g'&&parts[0].children.length>1&&!isSale()){
  const g=parts.pop();for(let c of [...g.children]){const box=g.cloneNode(false);box.removeAttribute('id');box.append(c);parts.push(box)}break
 }
 for(const n of parts){
  if(isSale()&&n.id==='columns'){
   const group=n.cloneNode(false);art.append(group);
   [...n.children].forEach((p,i)=>{const g=svgEl('g',{transform:strM(m)});g.append(p);addWrap(g,['العمود القصير','العمود الأوسط','العمود المرتفع'][i],mat(),group)});continue
  }
  const named={'contact-shadows':'ظل التلامس','amber-arrow':'السهم الزجاجي','base':'الطبقة الأساسية','accent':'الطبقة الملوّنة',glass:'الزجاج',cross:'منطقة التقاطع'};
  let label=(!customSVG&&labels[ix])||named[n.id]||('طبقة '+(ix+1));
  if(style==='classic')label=['البلاطة','الظل الممتد','لمعة الحافة','الحافة السفلية','ظل الرسم','الرسم الأبيض'][ix]||label;
  if(!customSVG&&style==='v1'&&slot!=='n')label=['التكوين الأساسي','ظل التلامس','الزجاج','الانعكاسات','اللمعة','الحافة'][ix]||label;
  const g=svgEl('g',{transform:strM(m)});g.append(n);const l=addWrap(g,label);
  if(n.id)l.dataset.kind=n.id;
  if(n.id==='contact-shadows'||label==='ظل التلامس')l.dataset.lock='1';
  ix++
 }
 if(isSale()){
  const use=Q('#frosted-glass use',art);if(use)use.setAttribute('transform',strM(m.inverse()));
  for(const f of A('[id^="bar-"]',art)){if(f.localName==='rect')f.closest('[data-l]').dataset.kind=f.id}
 }
 selected=(isSale()?vLayers().find(l=>l.dataset.kind==='amber-arrow'):vLayers()[0])?.dataset.l||'';syncLinks()
}
function resolveSelected(){if(!layer())selected=vLayers().at(-1)?.dataset.l||''}
function syncLinks(){
 const kind=t=>vLayers().find(l=>l.dataset.kind===t);
 const base=kind('base'),accent=kind('accent'),cross=kind('cross');
 if(cross&&base&&accent&&style==='odoo'){
  const inner=Q('#cross',cross),clip=kid(art,urlKey(inner?.getAttribute('clip-path')));
  if(inner&&clip){
   syncIntersection(base,accent,inner,clip);
   setMat(cross,getMat(accent));cross.style.display=cross.dataset.invisible==='none'||[base,accent].some(l=>l.style.display==='none')?'none':'';
   const norm=getMat(base.firstElementChild),m=norm.inverse().multiply(getMat(cross).inverse()).multiply(getMat(base)).multiply(norm);
   for(const [i,n] of [...clip.children].entries()){
    if(!n.hasAttribute('data-old'))n.dataset.old=n.getAttribute('transform')||'';
    n.setAttribute('transform',strM(m)+' '+n.dataset.old)
   }
  }
 }
 if(isSale())syncSales()
}
function linked(l){return l&&l.dataset.kind==='cross'&&style==='odoo'&&Q('[data-kind="accent"]',art)||l}
function bounds(l=layer()){
 if(glassLayer(l))return glassBounds(l);
 if(!l)return {x:0,y:0,w:1,h:1,cx:0,cy:0};
 let {x,y,width:w,height:h}=l.getBBox(),m=getMat(l);

 w=w||1;h=h||1;
 const co=[[x,y],[x+w,y],[x+w,y+h],[x,y+h]].map(([a,b])=>m.transformPoint({x:a,y:b})),xs=co.map(p=>p.x),ys=co.map(p=>p.y);x=Math.min(...xs);y=Math.min(...ys);w=Math.max(...xs)-x;h=Math.max(...ys)-y;
 return{x,y,w,h,cx:x+w/2,cy:y+h/2,rot:Math.atan2(m.b,m.a)*180/Math.PI}
}
function moveL(l,a,b){setMat(l,mat().translate(a,b).multiply(getMat(l)))}
function transformL(l,m){const b=bounds(l);setMat(l,around(b.cx,b.cy,m).multiply(getMat(l)))}
function removeLayer(){let l=layer();if(!l||l.dataset.lock)return;let k=l.dataset.kind;if(glassLayer(l))rShadow(l)?.remove();l.remove();
 if(style==='odoo'&&['base','accent'].includes(k))Q('[data-kind="cross"]',art)?.remove();

 selected='';resolveSelected();tool='pointer';mutate()}
function duplicate(){
 let l=layer();if(!l)return;if(glassLayer(l))return cloneRibbon(l);
 let n=l.cloneNode(true);n.dataset.l=uid();n.dataset.name+=' · نسخة';delete n.dataset.kind;delete n.dataset.lock;
 independent(n);
 l.after(n);moveL(n,18,18);selected=n.dataset.l;tool='pointer';mutate()
}
function mutate(){if(manyBatch)return;syncLinks();refresh();changed()}
function addShape(k){clearMany();
 const info={
 rect:['rect',{x:166,y:181,width:180,height:150,rx:20},'مستطيل'],
 ellipse:['ellipse',{cx:256,cy:256,rx:87,ry:87},'دائرة'],
 triangle:['path',{d:'M256 153L363 339H149Z'},'مثلث'],
 star:['path',{d:'M256 143L286 216L365 222L305 275L323 354L256 311L189 354L207 275L147 222L226 216Z'},'نجمة'],
 diamond:['path',{d:'M256 145L367 256L256 367L145 256Z'},'مُعيّن']};
 const [t,a,label]=info[k],n=svgEl(t,{...a,fill:'#6745db'});selected=addWrap(n,label).dataset.l;tab='props';tool='pointer';mutate();pane()
}
function stopNodes(){pathCtl?.destroy();pathCtl=null}
function unit(){return 512/(work.getBoundingClientRect().width||512)}
function pos(e){return new DOMPoint(e.clientX,e.clientY).matrixTransform(work.getScreenCTM().inverse())}
function pathsFor(l){
 if(!l)return[];
 if(glassLayer(l))return [glassTrace(l)].filter(Boolean);
 let list=A('path',l);if(!list.length){const use=Q('use',l),ref=kid(art,(use?.getAttribute('href')||use?.getAttribute('xlink:href')||'').slice(1));if(ref)list=ref.localName==='path'?[ref]:A('path',ref)}
 return list
}
function convertShape(l){
 const n=Q('rect,ellipse,circle,polygon,line,polyline',l);if(!n)return false;
 let get=k=>+n.getAttribute(k)||0,d='';
 if(n.localName==='rect'){let x=get('x'),y=get('y'),w=get('width'),h=get('height'),r=Math.min(w/2,n.hasAttribute('rx')?get('rx'):get('ry')),b=Math.min(h/2,n.hasAttribute('ry')?get('ry'):get('rx')),a=`A${r} ${b} 0 0 1 `;d=r&&b?`M${x+r} ${y}H${x+w-r}${a}${x+w} ${y+b}V${y+h-b}${a}${x+w-r} ${y+h}H${x+r}${a}${x} ${y+h-b}V${y+b}${a}${x+r} ${y}Z`:`M${x} ${y}H${x+w}V${y+h}H${x}Z`}
 else if(n.localName==='line')d=`M${get('x1')} ${get('y1')}L${get('x2')} ${get('y2')}`;
 else if(n.localName==='polyline')d='M'+n.getAttribute('points');
 else if(n.localName==='polygon')d='M'+n.getAttribute('points')+'Z';
 else{let a=get('r')||get('rx'),b=get('r')||get('ry'),x=get('cx'),y=get('cy');d=`M${x-a} ${y}A${a} ${b} 0 1 0 ${x+a} ${y}A${a} ${b} 0 1 0 ${x-a} ${y}Z`}
 const path=svgEl('path',{d});for(const a of n.attributes)if(!['x','y','x1','y1','x2','y2','width','height','rx','ry','cx','cy','r','points'].includes(a.name))path.setAttribute(a.name,a.value);n.replaceWith(path);return true
}
function nodeMode(){
 if(pixels())return toast("هذه صورة نقطية. استخدم القص أو الفرشاة");
 let l=layer();if(!l||l.dataset.lock)return toast('اختر طبقة غير مقفلة');if(l.style.display==='none')return toast('أظهر الطبقة أولًا حتى تتمكن من تعديل نقاطها');
 if(!pathsFor(l).length){if(!convertShape(l))return toast('اختر طبقة فيها مسار قابل للتحرير');syncLinks();changed()}
 tool='node';currentPath=0;selection();toolbar();properties()
}
function selection(){
 stopNodes();sel.replaceChildren();if(manyActive())return paintMany();if(isDrawing())return repaintDrawing();work.style.cursor=tool==='pen'?'crosshair':tool==='hand'?'grab':'default';art.style.pointerEvents=['pen','hand'].includes(tool)?'none':'';
 let l=layer();if(mode3||!l||tool==='hand'||tool==='pen'||l.style.display==='none')return;
 const u=unit(),ink='#7955ec';
 if(tool==='node'){
  const paths=pathsFor(l),path=paths[currentPath]||paths[0];if(!path){tool='pointer';return selection()}
  let p=path,refs=[path];
  if(!l.contains(path)){
   const g=svgEl('g',{transform:l.getAttribute('transform')||''},sel);
   p=svgEl('path',{d:path.getAttribute('d'),transform:l.firstElementChild.getAttribute('transform')||'',fill:'none',stroke:'none'},g)
  }
  const overlay=svgEl('g',{},sel);
  try{beginNodes(l,p,refs,overlay)}catch(e){console.warn(e);tool='pointer';return selection()}
  return
 }
 const {x,y,w,h,cx,cy}=bounds(l),locked=l.dataset.lock;
 svgEl('rect',{x,y,width:w,height:h,fill:'none',stroke:ink,'stroke-width':u*1.25,'pointer-events':'none',...(locked?{'stroke-dasharray':4*u}:{})},sel);
 if(locked)return;
 for(const [k,ix,iy]of [['nw',0,0],['n',.5,0],['ne',1,0],['e',1,.5],['se',1,1],['s',.5,1],['sw',0,1],['w',0,.5]]){
  if((w<35*u&&ix===.5)||(h<35*u&&iy===.5))continue;
  const size=u*8;
  svgEl('rect',{x:x+w*ix-size/2,y:y+h*iy-size/2,width:size,height:size,rx:u,fill:'#fff',stroke:ink,'stroke-width':1.35*u,'data-h':k,style:'cursor:'+k+'-resize'},sel)
 }
 svgEl('line',{x1:cx,x2:cx,y1:y,y2:y-21*u,stroke:ink,'stroke-width':u},sel);
 svgEl('circle',{cx,cy:y-24*u,r:4.6*u,stroke:ink,'stroke-width':u*1.4,fill:'white','data-h':'rotate',style:'cursor:grab'},sel);if(saleBar(l)&&Q('rect',l))radiusKnob(l,u)
}
let lastDown=null;
desk.addEventListener('pointerdown',e=>{
 if(mode3||e.target.closest('button,.toolbar,#contextbar,[data-path-control]')||drag||!(e.button===0||e.button===1))return;
 if(!e.target.closest('#board')&&tool!=='hand'&&e.button!==1)return;
 if(isDrawing()||tool==='node'&&e.button!==1)return;
 const point=pos(e);
 if(tool==='hand'||e.button===1){drag={action:'pan',id:e.pointerId,x:e.clientX,y:e.clientY,dx,dy}}
 else{
 const h=e.target.dataset.h,t=e.target.closest('[data-l]');
 if(!h&&(!t||!art.contains(t))){choose('');return}
 if(!h&&t&&(e.shiftKey||e.ctrlKey||e.metaKey)){multiToggle(t.dataset.l);return}
 if(!h&&t&&t.dataset.l===lastDown?.key&&performance.now()-lastDown.time<310&&Math.hypot(e.clientX-lastDown.x,e.clientY-lastDown.y)<4){lastDown=null;modeNode('move');return}
 lastDown=h?null:{key:t.dataset.l,time:performance.now(),x:e.clientX,y:e.clientY};
 if(!h&&t.dataset.l!==selected&&!multiHas(t.dataset.l))choose(t.dataset.l);
 const l=linked(layer());if(!l||l.dataset.lock||layer().dataset.lock||tool==='node')return;
 drag={id:e.pointerId,l,action:h||'move',point,m:getMat(l),b:bounds(l)};if(manyActive()){drag.many=multiDragStart();drag.b=multiBounds()}
 }
 desk.setPointerCapture(e.pointerId);e.preventDefault()
});
desk.addEventListener('pointermove',e=>{
 if(!drag||e.pointerId!==drag.id)return;
 const {action:k,l,point:p,m,b}=drag;
 if(k==='radius')return radiusDrag(l,e);
 if(k==='pan'){dx=drag.dx+(e.clientX-drag.x);dy=drag.dy+(e.clientY-drag.y);resizeScene();return}
 const v=pos(e);let x=v.x-p.x,y=v.y-p.y;
 if(k==='move'){
 if(e.shiftKey)Math.abs(x)>Math.abs(y)?y=0:x=0;
 const gx=snap&&!e.altKey&&Math.abs(b.cx+x-256)<4*unit(),gy=snap&&!e.altKey&&Math.abs(b.cy+y-256)<4*unit();
 if(gx)x=256-b.cx;if(gy)y=256-b.cy;$('guideH').hidden=!gy;$('guideV').hidden=!gx;
 if(drag.many)multiDragMove(drag.many,x,y);else setMat(l,mat().translate(x,y).multiply(m))
 }else if(k==='rotate'){
 let a=(Math.atan2(v.y-b.cy,v.x-b.cx)-Math.atan2(p.y-b.cy,p.x-b.cx))*180/Math.PI;if(e.shiftKey)a=Math.round(a/15)*15;
 setMat(l,around(b.cx,b.cy,mat().rotate(a)).multiply(m))
 }else{
 let sx=clamp(1+(k.includes('w')?-x:k.includes('e')?x:0)/b.w,.04,20),sy=clamp(1+(k.includes('n')?-y:k.includes('s')?y:0)/b.h,.04,20);
 if((aspect!==e.shiftKey)&&k.length===2)sx=sy=Math.abs(sx-1)>Math.abs(sy-1)?sx:sy;
 setMat(l,around(k.includes('w')?b.x+b.w:b.x,k.includes('n')?b.y+b.h:b.y,mat().scale(sx,sy)).multiply(m))
 }
 syncLinks();selection();syncBounds();preview()
});
function endDrag(e){if(!drag||e.pointerId!==drag.id)return;const was=drag.action;drag=null;$('guideV').hidden=$('guideH').hidden=true;if(was!=='pan'){changed();properties();layers()}}
for(const t of ['pointerup','pointercancel','lostpointercapture'])desk.addEventListener(t,endDrag);
desk.addEventListener('wheel',e=>{if(mode3)return;e.preventDefault();resizeZoom(Math.exp(-clamp(e.deltaY,-180,180)*.0014))},{passive:false});


let fillIndex=0;
function paints(l=layer()){
 if(glassLayer(l))return glassPaints(l);
 if(!l)return [];
 const found=A('[fill]',l).filter(e=>e.getAttribute('fill')!=='none');
 if(!found.length){const elem=Q('path,rect,circle,ellipse,polygon,polyline,use',l)||Q('g',l);if(elem)found.push(elem)}
 if(l.dataset.kind==='amber-arrow')found.sort((a,b)=>(a.getAttribute('fill')==='url(#amber)'?-1:b.getAttribute('fill')==='url(#amber)'?1:0));
 return found
}
function hex(s){s=(s||'#212133').trim();if(/^#[\da-f]{3}$/i.test(s))return '#'+s.slice(1).split('').map(c=>c+c).join('');if(/^#[\da-f]{6}$/i.test(s))return s;return {white:'#ffffff',black:'#000000'}[s]||'#212133'}
const offset=n=>{let a=n.getAttribute('offset')||'0';return parseFloat(a)*(a.includes('%')?1:100)};
function paintData(){
 let l=layer(),ps=paints(l);if(fillIndex>=ps.length)fillIndex=0;
 const p=ps[fillIndex]||l,f=p?.getAttribute(glassLayer(l)?glassPaintKey(p):'fill'),id=urlKey(f),g=id&&kid(art,id),stops=g?A('stop',g):[];
 if(!stops[stopIndex])stopIndex=0;
 const stop=stops[stopIndex],c=hex(stop?stop.getAttribute('stop-color'):f);
 return{l,ps,p,g:stops.length?g:null,stops,stop,c}
}
function paintPanel(){
 const {ps,p,g,stop,stops,c}=paintData();if(!p)return '';
 const multi=ps.length>1?`<select id="fillSel" aria-label="مساحة التلوين">${ps.map((v,i)=>`<option value="${i}" ${i===fillIndex?'selected':''}>${i+1} · ${esc(glassLayer()?glassPaintName(layer(),v):urlKey(v.getAttribute('fill'))||'لون ثابت')}</option>`).join('')}</select>`+gap:'';
 let gradhtml='';
 if(g){
 const css=stops.map(t=>hex(t.getAttribute('stop-color'))+' '+offset(t)+'%').join(',');
 gradhtml=`<div class="gradbar" title="انقر لإضافة نقطة لون" style="background:linear-gradient(to right,${css})">${stops.map((s,i)=>`<button data-stop="${i}" title="نقطة ${i+1}" style="left:${offset(s)}%;background:${hex(s.getAttribute('stop-color'))}" class="${stopIndex===i?'on':''}"></button>`).join('')}</div>`
 }
 return grp('التعبئة',multi+gradhtml+`<div class="row" dir="ltr">${colorField('color',c)}${g?numSmall('offset',offset(stop),'%'):''}${g?I('delStop','Minus','حذف نقطة اللون','sm'):''}</div>`+palette(c.toLowerCase())+(g?range('stopAlpha','عتامة اللون',(stop.getAttribute('stop-opacity')??1)*100,0,100,1,'%'):''),`<div class="miniSegment">${B('paint:flat','ثابت','',g?'':'on')+B('paint:grad','تدرّج','',g?'on':'')}</div>`)
}
function numSmall(k,v,s){return `<div style="width:61px">${num(k,'',v,0,100,.1,s)}</div>`}
function newGradient(){
 const {p,c}=paintData(),id=uid();let g=svgEl('linearGradient',{id,x1:'0',x2:'1',y1:'0',y2:'.75'},Q('defs',art));svgEl('stop',{offset:0,'stop-color':c},g);svgEl('stop',{offset:1,'stop-color':'#ffd7a8'},g);p.setAttribute(glassLayer()?glassPaintKey(p):'fill','url(#'+id+')');stopIndex=0
}
function propFlat(){
 const l=layer();
 if(isDrawing()&&tab!=='canvas')return drawInspector();
 if(manyActive()&&tab!=='canvas')return multiInspect();
 if(tool==='node'&&tab==='props'&&l)return nodeInspector(l);
 if(tab==='canvas'||!l)return grp('خلفية المعاينة',backgroundBtns())+grp('مساحة الرسم',`<div class="grid2" dir="ltr">${['W','H'].map(k=>`<div class="field"><span>${k}</span><bdi>512 px</bdi></div>`).join('')}</div>`+gap+`<div class="grid2">${B('grid','الشبكة','Grid3x3','textbtn '+($('gridlines').hidden?'':'on'))+B('snap','الالتقاط','Magnet','textbtn '+(snap?'on':''))}</div>`)+grp('الرمز',B('launcher','معاينة في واجهة التطبيقات','Grid2x2','outlined wide')+gap+B('file','فتح ملف SVG','FolderOpen','outlined wide'))+`<div class="tip">حدّد طبقة من القائمة أو من الرسم لعرض أدوات تحريرها. يحدّد النقر المزدوج نقاط المسار.</div>`;
 if(l.dataset.lock)return grp('طبقة مقفلة',B('lock:'+selected,'إلغاء القفل','LockKeyholeOpen'));
 const b=bounds(l),r=Q('rect',l),canRound=!pixels(l)&&r&&!saleBar(l)&&!Q('path,use',l),s=glassLayer(l)?Q('[data-border]',l):Q('path,rect,circle,ellipse,polygon,line',l)||l;
 const align=[['l','AlignStartVertical','يسار'],['cx','AlignCenterVertical','توسيط أفقي'],['r','AlignEndVertical','يمين'],['t','AlignStartHorizontal','أعلى'],['cy','AlignCenterHorizontal','توسيط رأسي'],['b','AlignEndHorizontal','أسفل']];
 const nd=pixels(l)?rasterPanel(l):glassLayer(l)?glassPanel(l):saleBar(l)?barControls(l):'';
 return nd+grp('الموضع والحجم',`<div class="row align">${align.map(([a,i,t],j)=>(j===3?sep:'')+I('align:'+a,i,t)).join('')}</div><div dir="ltr" class="grid2">${num('x','X',b.x)+num('y','Y',b.y)+num('w','W',b.w,1,3000)+num('h','H',b.h,1,3000)+num('rot','@RotateCw',b.rot,-360,360,.1,'°')+(canRound?num('radius','@Radius',+(r.getAttribute('rx')||0),0,1000):B('rename','تسمية','Pencil'))}</div>`+(glassLayer(l)?'':range('opacity','العتامة',(l.getAttribute('opacity')??1)*100,0,100,1,'%')),I('aspect',aspect?'Link2':'Unlink2','تثبيت النسبة','sm '+(aspect?'on':'')))+
 (glassLayer(l)||pixels(l)?'':paintPanel())+grp('الحدود',`<div class="row" dir="ltr">${colorField('stroke',hex(s.getAttribute('stroke')))}<div style="width:86px">${num('sw','',s.getAttribute('stroke-width')||0,0,120,.1,'px')}</div></div>`,I('noStroke','Minus','إزالة الحدود','sm'))+grp('الطبقة',`<div class="grid2">${B('duplicate','تكرار','Copy')+B('rename','تسمية','Pencil')}</div>`)
}
function properties(){
 const tabs=mode3?[['scene','المشهد'],['material','الخامة'],['transform','التحويل']]:[['props','الخصائص'],['canvas','لوحة الرسم']];
 $('tabs').innerHTML=tabs.map(([k,n])=>B('tab:'+k,n,'',tab===k?'on':'')).join('');
 let scroll=prop.scrollTop;prop.innerHTML=mode3?prop3():propFlat();prop.scrollTop=scroll;if(tool==='node')syncPointPanel()
}
function vectorField(k,v){
 if(layer()?.dataset.lock)return;
 if(rasterField(k,v)){preview();return}
 if(["color","offset","stopAlpha"].includes(k))detachPaint();
 if(glassFields.includes(k)&&glassLayer())return glassField(k,v);
 const l=layer();if(!l||l.dataset.lock)return;
 const obj=linked(l),b=bounds(obj),r=Q('rect',l),s=glassLayer(l)?Q('[data-border]',l):Q('path,rect,circle,ellipse,polygon,line',l)||l,{p,g,stop,stops}=paintData();
 switch(k){
 case 'x':case 'y':moveL(obj,k==='x'?v-b.x:0,k==='y'?v-b.y:0);break;
 case 'w':case 'h':{let z=clamp(v/(b[k]||1),.015,80);setMat(obj,around(b.x,b.y,mat().scale(k==='w'||aspect?z:1,k==='h'||aspect?z:1)).multiply(getMat(obj)));break}
 case 'rot':transformL(obj,mat().rotate(v-b.rot));break;
 case 'opacity':l.setAttribute('opacity',v/100);break;
 case 'radius':r.setAttribute('rx',Math.min(v,+r.getAttribute('width')/2,+r.getAttribute('height')/2));break;
 case 'color':if(g){stop.setAttribute('stop-color',v);const bar=Q('.gradbar',prop);if(bar){bar.children[stopIndex].style.background=v;bar.style.background='linear-gradient(to right,'+stops.map(t=>hex(t.getAttribute('stop-color'))+' '+offset(t)+'%').join(',')+')'}}else p.setAttribute(glassLayer(l)?glassPaintKey(p):'fill',v);break;
 case 'offset':{const min=stopIndex?offset(stops[stopIndex-1]):0,max=stopIndex<stops.length-1?offset(stops[stopIndex+1]):100;v=clamp(v,min,max);stop.setAttribute('offset',v/100);let el=Q('.gradbar');if(el){el.children[stopIndex].style.left=v+'%';el.style.background='linear-gradient(to right,'+stops.map(t=>hex(t.getAttribute('stop-color'))+' '+offset(t)+'%').join(',')+')'}break}
 case 'stopAlpha':stop?.setAttribute('stop-opacity',v/100);break;
 case 'stroke':s.setAttribute('stroke',v);if(!+s.getAttribute('stroke-width'))s.setAttribute('stroke-width','1');break;
 case 'sw':s.setAttribute('stroke-width',v);if(!s.getAttribute('stroke')||s.getAttribute('stroke')==='none')s.setAttribute('stroke','#212133');break;
 }
 syncLinks();if(tool!=='node'||!['color','offset','stopAlpha','opacity','stroke','sw'].includes(k))selection();syncBounds();preview()
}
function propApply(k,v){if(mode3)modelField(k,v);else vectorField(k,v)}
function applyPreset(k,v){propApply(k,v);changed();properties();layers()}
function fieldChange(e){
 const n=e.target;let k=n.dataset.f||n.dataset.hex;
 if(!k)return;
 let v=n.value;
 if(n.type==='number'||n.type==='range'){if(n.value===''||!Number.isFinite(+n.value))return;v=clamp(Number(n.value),Number(n.min),Number(n.max))}
 else{if(!v.startsWith('#'))v='#'+v;if(!/^#[\da-f]{6}$/i.test(v))return;const box=n.closest('.field');box.querySelector('[type=color]').style.setProperty('--color',v);if(!n.dataset.hex)box.querySelector('[type=text]').value=v}
 setFields(k,v);propApply(k,v)
}
prop.addEventListener('input',fieldChange);
prop.addEventListener('change',e=>{
 const n=e.target;
 if(n.id==='fillSel'){fillIndex=+n.value;stopIndex=0;properties();return}
 if(n.id==='pathSel'){currentPath=+n.value;rememberNode=null;selection();properties();return}
 if(!n.dataset.f&&!n.dataset.hex)return;
 fieldChange(e);changed();layers();if(n.type!=='number'&&n.type!=='text')properties()
});
prop.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.tagName==='INPUT')e.target.blur()});
prop.addEventListener('pointerdown',e=>{
 const bar=e.target.closest('.gradbar');if(!bar)return;e.preventDefault();
 detachPaint();
 let {g,stops,c}=paintData();const rect=bar.getBoundingClientRect(),pct=x=>clamp((x-rect.left)/rect.width*100,0,100);
 if(e.target.dataset.stop===undefined){
 let v=pct(e.clientX),idx=stops.findIndex(s=>offset(s)>v),s=svgEl('stop',{offset:v/100,'stop-color':c});g.insertBefore(s,stops[idx]||null);stopIndex=idx<0?stops.length:idx;changed();properties();preview();return
 }
 stopIndex=+e.target.dataset.stop;A('button',bar).forEach((n,i)=>n.classList.toggle('on',i===stopIndex));bar.setPointerCapture(e.pointerId);
 bar.onpointermove=u=>{if(bar.hasPointerCapture(u.pointerId))vectorField('offset',pct(u.clientX))};
 bar.onlostpointercapture=()=>{bar.onpointermove=null;changed();properties();layers()}
});
function actFlat(k,x){
 const l=layer(),obj=linked(l),b=bounds(obj);
 if(['pointer','hand'].includes(k)){tool=k;penPoints=[];selection();toolbar();properties();return}
 if(k==='add')return addShape(x);

 if(k==='node')return nodeMode();
 if(['smooth','corner','removeNode'].includes(k)){const f=k==='removeNode'?'remove':k;if(!pathCtl?.[f]())toast('حدّد نقطة قابلة للتعديل أولًا');return}
 if(!l)return;
 if(k==='aspect'){aspect=!aspect;properties();return}
 if(k==='duplicate')return duplicate();
 if(l.dataset.lock)return toast('ألغِ قفل الطبقة أولًا');
 if(k==='delete')return removeLayer();
 if(k==='paint'){const {p,g,c}=paintData();if(x==='flat'&&g){if(glassLayer(l)&&!p.dataset.paintChannel)p.dataset.paintChannel=g.id.slice((l.dataset.refprefix||'').length);p.setAttribute(glassLayer(l)?glassPaintKey(p):'fill',c)}if(x==='grad'&&!g)newGradient()}
 if(k==='delStop'){detachPaint();const {stop,stops}=paintData();if(stops.length<=2)return toast('يلزم لونان على الأقل للتدرّج');stop?.remove();stopIndex=0}
 if(k==='noStroke'){const s=glassLayer(l)?Q('[data-border]',l):Q('path,rect,circle,ellipse,polygon,line',l)||l;s.setAttribute('stroke','none');s.setAttribute('stroke-width','0')}
 if(k==='align')moveL(obj,({l:-b.x,r:512-b.x-b.w,cx:256-b.cx})[x]||0,({t:-b.y,b:512-b.y-b.h,cy:256-b.cy})[x]||0);
 if(k==='flipx'||k==='flipy')transformL(obj,mat().scale(k==='flipx'?-1:1,k==='flipy'?-1:1));
 if(k==='raise'||k==='lower'){
 let a=vLayers(),o=a[a.indexOf(l)+(k==='raise'?1:-1)];if(!o)return toast('بلغت نهاية ترتيب الطبقات');k==='raise'?o.after(l):o.before(l)
 }
 mutate()
}
