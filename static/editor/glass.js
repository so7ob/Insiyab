const paintIds=['amber','arrowhead','golden-refraction','lip','head-rim','lower-rim','glint','warm-light','peach','gold','bend-glow','fold-right','fold-left','fold-seam','under-fold','reflected-sun','sunset','light-cut','left-glow','left-haze'],
paintLabels=['جسم الشريط','رأس السهم','انكسار الضوء','حافة البداية','حافة الرأس','الحافة السفلية','البريق','الضوء الدافئ','لون البداية','الوهج الذهبي','ضوء الانحناء','الثنية اليمنى','الثنية اليسرى','خط الانحناء','الظل الداخلي','الضوء المنعكس','ضوء النهاية','اللمعة الدقيقة','وهج البداية','الضباب'];
function glassPaints(l){
 const nodes=A('[fill],[stroke]',l).filter(n=>n.localName!=='use');
 return paintIds.map(id=>nodes.find(n=>n.dataset.paintChannel===id||urlKey(n.getAttribute('fill'))===glassId(l,id)||urlKey(n.getAttribute('stroke'))===glassId(l,id))).filter(Boolean)
}
function glassPaintKey(p){return p.localName==='path'&&p.parentNode?.id?.endsWith('edge-reflection')?'stroke':'fill'}
function glassPaintName(l,p){
 let id=p.dataset.paintChannel||urlKey(p.getAttribute(glassPaintKey(p)))?.slice((l.dataset.refprefix||'').length);
 return paintLabels[paintIds.indexOf(id)]||'التدرّج'
}
function recolorGlass(l,col){
 const floats=v=>[1,3,5].map(i=>parseInt(v.slice(i,i+2),16)/255),asHEX=c=>'#'+c.map(v=>Math.round(clamp(v,0,1)*255).toString(16).padStart(2,'0')).join('');
 const tint=floats(col),lum=c=>c[0]*.299+c[1]*.587+c[2]*.114;
 const neutral=lum(floats('#ffae36'));
 function repr(base){
  const src=floats(hex(base)),lo=lum(src),q=Math.min(.96,Math.max(0,(lo-neutral)/(1-neutral)));
  return asHEX(tint.map((v,i)=>clamp(v*(lo<neutral?.13+.87*lo/neutral:1),0,1)*(1-q)+q))
 }
 for(const id of paintIds){
  const grad=glassRef(l,id);if(!grad)continue;
  for(const st of A('stop',grad)){
   if(!st.dataset.colorSource)st.dataset.colorSource=st.getAttribute('stop-color');
   st.setAttribute('stop-color',repr(st.dataset.colorSource))
  }
 }
 for(const p of glassPaints(l)){
  const key=glassPaintKey(p);
  if(!urlKey(p.getAttribute(key))){if(!p.dataset.flatBase)p.dataset.flatBase=p.getAttribute(key);p.setAttribute(key,repr(p.dataset.flatBase))}
  else if(p.dataset.paintChannel){const g=kid(art,urlKey(p.getAttribute(key)));if(g)for(const st of A('stop',g)){if(!st.dataset.colorSource)st.dataset.colorSource=st.getAttribute('stop-color');st.setAttribute('stop-color',repr(st.dataset.colorSource))}}
 }
 const edge=Q('use',glassRef(l,'edge-reflection'));if(edge)edge.setAttribute('stroke',asHEX(tint.map(v=>v*.7)));
 const fold=Q('path[fill^="#"]',glassRef(l,'lower-ribbon'));if(fold&&!fold.dataset.paintChannel)fold.setAttribute('fill',asHEX(tint.map(v=>v*.33+.67)));
 l.dataset.tint=col
}
function resetGlassPaint(l){
 const get=k=>glassRef(l,k),base=masterSales().s;
 for(const id of paintIds){
  const old=get(id),original=Q('#'+id,base);if(!old||!original)continue;
  const n=original.cloneNode(true);n.id=old.id;old.replaceWith(n)
 }
 for(const p of glassPaints(l))if(p.dataset.paintChannel){
  const k=glassPaintKey(p),other=urlKey(p.getAttribute(k));if(other&&!paintIds.includes(other))kid(art,other)?.remove();
  p.setAttribute(k,'url(#'+glassId(l,p.dataset.paintChannel)+')');delete p.dataset.paintChannel;delete p.dataset.flatBase
 }
 Q('use',get('edge-reflection'))?.setAttribute('stroke','#D67022');
 const fold=Q('path[fill^="#"]',get('lower-ribbon'));if(fold)fold.setAttribute('fill','#FFE3B0');
 delete l.dataset.tint;stopIndex=0;fillIndex=0;updateRibbonGeometry(l);mutate()
}
function glassField(k,v){
 const l=layer(),get=id=>glassRef(l,id);
 switch(k){
 case 'tint':recolorGlass(l,v);break;
 case 'sheen':get('edge-reflection').setAttribute('opacity',v/100);break;
 case 'blur':Q('feGaussianBlur',get('transmission')).setAttribute('stdDeviation',v);break;
 case 'rim':l.dataset.rim=v;for(const p of A('path',get('edge-reflection')))p.setAttribute('stroke-width',v);break;
 case 'softShadow':l.dataset.softShadow=v/100;syncSales();break;
 case 'frost':get('frosted-glass').setAttribute('opacity',v/100);break;
 case 'glassAlpha':l.setAttribute('opacity',v/100);syncSales();break
 }
 preview()
}
const glassFields=['tint','sheen','blur','rim','softShadow','frost','glassAlpha'];
const groups11={head:[6,15,'رأس السهم'],peak:[2,3,'القمة'],valley:[4,5,'القاع'],start:[0,1,'البداية']};
function ribbonSet(key){
 const l=layer(),[from,to]=groups11[key],ids=anchorKeys(l).flatMap((n,i)=>n>=from&&n<=to||key==='start'&&n>=20||key==='peak'&&n>=18&&n<20||key==='valley'&&n>=16&&n<18?[i]:[]);
 if(!ids.length)return toast('هذه المجموعة غير موجودة في المسار الحالي');
 modeNode('move');pathCtl?.selectMany(ids);syncPointPanel();pane();toast('اسحب نقطة محددة لتحريك المجموعة، أو استخدم الأسهم')
}
function ribbonGroupHTML(){return `<div class="rSections">${Object.entries(groups11).map(([k,[a,b,t]])=>B('piece:'+k,t,'','rPiece')).join('')}</div>`}
function glassPanel(l){
 const get=k=>glassRef(l,k),sw=glassMode==='all',t=l.dataset.tint||'#ffae36';
 const material=grp('لون الزجاج',switches([['all','السهم كاملًا'],['surface','حسب السطح']],glassMode,'glassMode')+(sw?gap+colorField('tint',t)+palette(t,'tint'):''),I('glassDefault','RotateCcw','استعادة ألوان السهم فقط','sm'));
 return grp('السهم الزجاجي',B('node','تحرير نقاط المسار','Spline','outlined wide')+gap+ribbonGroupHTML()+`<p class="miniHelp">حدّد جزءًا لتحريكه مع انحناءاته.</p>`,I('restoreShape','RotateCcw','استعادة شكل السهم دون تغيير ألوانه','sm'))+material+(sw?'':paintPanel())+
 grp('خصائص الزجاج',range('glassAlpha','العتامة',+(l.getAttribute('opacity')??1)*100,0,100,1,'%')+range('sheen','لمعة الحافة',+(get('edge-reflection').getAttribute('opacity')??1)*100,0,100,1,'%')+
 range('rim','سُمك اللمعة',+(l.dataset.rim??9),0,26,.5)+range('frost','التغشية',+(get('frosted-glass').getAttribute('opacity')??1)*100,0,100,1,'%')+
 range('blur','التمويه',+Q('feGaussianBlur',get('transmission')).getAttribute('stdDeviation'),0,22,.1)+range('softShadow','ظل التلامس',+(l.dataset.softShadow??1)*100,0,100,1,'%'))
}
function barControls(l){
 let r=Q('rect',l),max=r?Math.min(+r.getAttribute('width'),+r.getAttribute('height'))/2:0;
 return grp('زوايا العمود',r?(range('radius','الاستدارة',+r.getAttribute('rx'),0,max,.1)+gap+B('freeBar','تحويل إلى مسار حر','Spline','textbtn wide')+`<p class="miniHelp">اسحب المقبض الدائري داخل العمود لضبط الزوايا الأربع معًا.</p>`):B('restoreShape','استعادة شكل العمود','RotateCcw','outlined wide'),r?I('restoreShape','RotateCcw','استعادة الشكل وإبقاء اللون','sm'):'')
}
function radiusKnob(l,u){
 const rect=Q('rect',l);if(!rect)return;
 const m=work.getScreenCTM().inverse().multiply(rect.getScreenCTM()),x=+rect.getAttribute('x'),y=+rect.getAttribute('y'),rx=+rect.getAttribute('rx');
 const v=new DOMPoint(x+Math.max(rx,10),y+Math.max(rx,10)).matrixTransform(m);
 svgEl('circle',{cx:v.x,cy:v.y,r:u*5,fill:'#fff',stroke:'#6942da','stroke-width':1.6*u,'data-h':'radius',style:'cursor:nwse-resize'},sel);
 svgEl('circle',{cx:v.x,cy:v.y,r:u*1.8,fill:'#6942da','pointer-events':'none'},sel)
}
function radiusDrag(l,e){
 const rect=Q('rect',l),pt=new DOMPoint(e.clientX,e.clientY).matrixTransform(rect.getScreenCTM().inverse()),max=Math.min(+rect.getAttribute('width'),+rect.getAttribute('height'))/2,
 v=clamp((pt.x+pt.y-(+rect.getAttribute('x'))-(+rect.getAttribute('y')))/2,0,max);
 Sattr(rect,{rx:fmt(v)});setFields('radius',v);syncLinks();selection();preview()
}
